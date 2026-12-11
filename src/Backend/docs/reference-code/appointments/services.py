"""Booking and appointment-lifecycle rules.

Views authenticate the caller and delegate here. Every business rule and every
transaction boundary lives in this module, so no endpoint can bypass them.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction

from accounts.models import DoctorProfile, PatientProfile, User
from accounts.services import profile_is_complete
from appointments import clock
from appointments.availability import Slot, get_booking_policy, resolve_slot
from appointments.exceptions import (
    CancellationCutoffPassed,
    DoctorNotBookable,
    Forbidden,
    InvalidStatusTransition,
    NotFound,
    PatientRequired,
    ProfileIncomplete,
    SlotAlreadyBooked,
    Unprocessable,
)
from appointments.models import ACTIVE_STATUSES, Appointment, AppointmentHistory, Payment

logger = logging.getLogger(__name__)

Status = Appointment.Status

SLOT_GUARD_CONSTRAINTS = frozenset({"appointments_ex_doctor_no_overlap", "appointments_uq_active_doctor_slot"})

# Ways in which the acting user can be related to an appointment.
OWNER = "owner"  # the patient the appointment belongs to
ASSIGNED = "assigned"  # the doctor the appointment belongs to
RECEPTIONIST, ADMIN = User.Role.RECEPTIONIST, User.Role.ADMIN
STAFF = (RECEPTIONIST, ADMIN)

# ---------------------------------------------------------------------------
# The state machine: which transitions exist and who may perform them.
# Anything not listed does not exist (PENDING -> COMPLETED, anything out of the
# terminal states COMPLETED / CANCELLED, ...).
# ---------------------------------------------------------------------------
WHO_MAY = {
    (Status.PENDING, Status.CONFIRMED): STAFF,
    (Status.PENDING, Status.CANCELLED): (OWNER, ASSIGNED, *STAFF),
    (Status.CONFIRMED, Status.COMPLETED): (ASSIGNED, *STAFF),
    (Status.CONFIRMED, Status.CANCELLED): STAFF,
}
WHO_MAY_RESCHEDULE = (OWNER, *STAFF)  # only while PENDING, see reschedule_appointment()
ACTION_OF = {Status.CONFIRMED: "confirm", Status.COMPLETED: "complete", Status.CANCELLED: "cancel"}
ACTION_ORDER = ("confirm", "complete", "reschedule", "cancel")


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def _lock_doctor(doctor_id: int) -> DoctorProfile:
    """Lock the doctor's profile row until the surrounding transaction ends.

    SELECT ... FOR UPDATE makes every booking / reschedule / schedule edit for
    the same doctor wait in line, so the "is the slot free?" check that follows
    can never interleave with another booking for that doctor.
    """
    try:
        return DoctorProfile.objects.select_for_update(of=("self",)).select_related("user").get(pk=doctor_id)
    except DoctorProfile.DoesNotExist:
        raise NotFound("No doctor profile exists for this user.", code="DOCTOR_NOT_FOUND") from None


def _ensure_bookable(doctor: DoctorProfile) -> None:
    is_bookable = (
        doctor.user.is_active
        and doctor.approval_status == DoctorProfile.ApprovalStatus.APPROVED
        and doctor.is_accepting_appointments
    )
    if not is_bookable:
        raise DoctorNotBookable()


def _ensure_slot_is_free(doctor: DoctorProfile, slot: Slot, *, exclude_pk: int | None = None) -> None:
    clashes = Appointment.objects.filter(
        doctor=doctor, status__in=ACTIVE_STATUSES, start_at__lt=slot.end_at, end_at__gt=slot.start_at
    )
    if exclude_pk is not None:
        clashes = clashes.exclude(pk=exclude_pk)
    if clashes.exists():
        raise SlotAlreadyBooked()


def _is_slot_conflict(exc: IntegrityError) -> bool:
    """True when the IntegrityError was raised by one of the slot guard constraints."""
    diag = getattr(exc.__cause__, "diag", None)
    return getattr(diag, "constraint_name", None) in SLOT_GUARD_CONSTRAINTS


def _load_appointment(appointment_id: int) -> Appointment:
    try:
        return Appointment.objects.select_related("doctor", "patient").get(pk=appointment_id)
    except Appointment.DoesNotExist:
        raise NotFound("No appointment exists with this id.", code="APPOINTMENT_NOT_FOUND") from None


def _actor_kinds(actor: User, appointment: Appointment) -> frozenset[str]:
    kinds = {actor.role}
    if actor.role == User.Role.PATIENT and appointment.patient_id == actor.pk:
        kinds.add(OWNER)
    if actor.role == User.Role.DOCTOR and appointment.doctor_id == actor.pk:
        kinds.add(ASSIGNED)
    return frozenset(kinds)


def _require(from_status: str, to_status: str, kinds: frozenset[str]) -> None:
    allowed = WHO_MAY.get((from_status, to_status))
    if allowed is None:
        raise InvalidStatusTransition(from_status, to_status)  # no such transition: 409
    if not kinds & set(allowed):
        raise Forbidden()  # the transition exists, but not for this actor: 403


def _assert_before_cutoff(appointment: Appointment, kinds: frozenset[str]) -> None:
    """Patients may only change their appointment until N hours before it starts (staff always may)."""
    if OWNER in kinds:
        cutoff = get_booking_policy().cancellation_cutoff_hours
        if clock.now() > appointment.start_at - timedelta(hours=cutoff):
            raise CancellationCutoffPassed(cutoff)


def _cas(appointment: Appointment, from_status: str, **changes) -> None:
    """Compare-and-swap: apply `changes` only if the status is still `from_status`.

    Two staff members acting on the same appointment at the same time -> exactly one wins.
    """
    updated = Appointment.objects.filter(pk=appointment.pk, status=from_status).update(**changes)
    if updated != 1:
        raise InvalidStatusTransition(from_status, changes["status"])


def _log(appointment, action, actor, *, from_status="", to_status="", from_start_at=None, to_start_at=None, note=""):
    AppointmentHistory.objects.create(
        appointment=appointment,
        action=action,
        from_status=from_status,
        to_status=to_status,
        from_start_at=from_start_at,
        to_start_at=to_start_at,
        changed_by=actor,
        note=note,
    )


def allowed_actions(appointment: Appointment, actor: User) -> list[str]:
    """What `actor` may do to the appointment right now. The UI shows exactly these buttons;
    the services below enforce the very same rules."""
    kinds = _actor_kinds(actor, appointment)
    actions = [
        ACTION_OF[to_status]
        for (from_status, to_status), allowed in WHO_MAY.items()
        if from_status == appointment.status and kinds & set(allowed)
    ]
    if appointment.status == Status.PENDING and kinds & set(WHO_MAY_RESCHEDULE):
        actions.append("reschedule")
    try:
        _assert_before_cutoff(appointment, kinds)
    except CancellationCutoffPassed:
        actions = [action for action in actions if action not in ("reschedule", "cancel")]
    return sorted(actions, key=ACTION_ORDER.index)


# ---------------------------------------------------------------------------
# Booking
# ---------------------------------------------------------------------------
def book_appointment(
    *,
    actor: User,
    doctor_id: int,
    start_at: datetime,
    patient_id: int | None = None,
    channel: str = Appointment.Channel.ONLINE,
    reason_for_visit: str = "",
) -> Appointment:
    """Create a PENDING appointment. Patients book for themselves; staff book on behalf of a patient."""
    if actor.role == User.Role.PATIENT:
        if not profile_is_complete(actor):
            raise ProfileIncomplete()
        patient_id, channel = actor.pk, Appointment.Channel.ONLINE
    elif actor.role in STAFF:
        if patient_id is None:
            raise PatientRequired()
    else:
        raise Forbidden()

    try:
        with transaction.atomic():
            doctor = _lock_doctor(doctor_id)  # (1) serialise all bookings for this doctor
            _ensure_bookable(doctor)
            try:
                patient = PatientProfile.objects.get(user_id=patient_id)
            except PatientProfile.DoesNotExist:
                raise NotFound("No patient profile exists for this user.", code="PATIENT_NOT_FOUND") from None
            slot = resolve_slot(doctor, start_at)  # (2) grid / lead-time / horizon validation
            _ensure_slot_is_free(doctor, slot)  # (3) overlap check, race-free thanks to (1)
            appointment = Appointment.objects.create(  # (4) the DB guard re-checks atomically
                doctor=doctor,
                patient=patient,
                start_at=slot.start_at,
                end_at=slot.end_at,
                status=Status.PENDING,
                reason_for_visit=reason_for_visit,
                channel=channel,
                booked_by=actor,
            )
            _log(appointment, AppointmentHistory.Action.BOOKED, actor, to_status=Status.PENDING, to_start_at=slot.start_at)
            return appointment
    except IntegrityError as exc:
        if _is_slot_conflict(exc):
            logger.info("Slot conflict rejected by the database guard: %s", exc)
            raise SlotAlreadyBooked() from exc
        raise


# ---------------------------------------------------------------------------
# Reschedule / cancel
# ---------------------------------------------------------------------------
def reschedule_appointment(*, actor: User, appointment_id: int, new_start_at: datetime) -> Appointment:
    """Move a PENDING appointment to another slot of the same doctor (same rules as a new booking)."""
    with transaction.atomic():
        appointment = _load_appointment(appointment_id)
        kinds = _actor_kinds(actor, appointment)
        if appointment.status != Status.PENDING:
            raise InvalidStatusTransition(
                appointment.status, appointment.status, "Only pending appointments can be rescheduled."
            )
        if not kinds & set(WHO_MAY_RESCHEDULE):
            raise Forbidden()
        _assert_before_cutoff(appointment, kinds)

        doctor = _lock_doctor(appointment.doctor_id)
        slot = resolve_slot(doctor, new_start_at)
        _ensure_slot_is_free(doctor, slot, exclude_pk=appointment.pk)
        _cas(appointment, Status.PENDING, start_at=slot.start_at, end_at=slot.end_at, updated_at=clock.now())
        _log(
            appointment,
            AppointmentHistory.Action.RESCHEDULED,
            actor,
            from_start_at=appointment.start_at,
            to_start_at=slot.start_at,
        )
        appointment.refresh_from_db()
        return appointment


def cancel_appointment(*, actor: User, appointment_id: int, reason_code: str | None = None) -> Appointment:
    """Cancel an appointment. Its slot is released automatically: cancelled rows are ignored by the guard."""
    with transaction.atomic():
        appointment = _load_appointment(appointment_id)
        kinds = _actor_kinds(actor, appointment)
        _require(appointment.status, Status.CANCELLED, kinds)
        _assert_before_cutoff(appointment, kinds)

        if OWNER in kinds and not kinds & set(STAFF):
            reason_code = Appointment.CancellationReason.PATIENT_REQUEST  # a patient always cancels on own request
        elif reason_code not in Appointment.CancellationReason.values:
            reason_code = Appointment.CancellationReason.CLINIC_REQUEST

        was_confirmed = appointment.status == Status.CONFIRMED
        now = clock.now()
        _cas(
            appointment,
            appointment.status,
            status=Status.CANCELLED,
            cancelled_by=actor,
            cancelled_at=now,
            cancellation_reason=reason_code,
            updated_at=now,
        )
        if was_confirmed:  # a paid appointment cancelled by the clinic is refunded
            Payment.objects.filter(appointment=appointment, status=Payment.Status.PAID).update(
                status=Payment.Status.REFUNDED, refunded_at=now
            )
        _log(appointment, AppointmentHistory.Action.CANCELLED, actor, from_status=appointment.status, to_status=Status.CANCELLED)
        appointment.refresh_from_db()
        return appointment


# ---------------------------------------------------------------------------
# Receptionist / doctor actions
# ---------------------------------------------------------------------------
def confirm_appointment(
    *,
    actor: User,
    appointment_id: int,
    amount: Decimal | None = None,
    method: str = Payment.Method.CASH,
    notes: str = "",
) -> Appointment:
    """PENDING -> CONFIRMED together with the offline payment record, in one transaction."""
    if method not in Payment.Method.values:
        raise Unprocessable(f"Unknown payment method '{method}'.", code="INVALID_PAYMENT_METHOD")
    with transaction.atomic():
        appointment = _load_appointment(appointment_id)
        _require(appointment.status, Status.CONFIRMED, _actor_kinds(actor, appointment))
        if amount is None:
            amount = appointment.doctor.consultation_fee
        now = clock.now()
        _cas(appointment, Status.PENDING, status=Status.CONFIRMED, confirmed_by=actor, confirmed_at=now, updated_at=now)
        Payment.objects.create(
            appointment=appointment, amount=amount, method=method, received_by=actor, paid_at=now, notes=notes
        )
        _log(appointment, AppointmentHistory.Action.CONFIRMED, actor, from_status=Status.PENDING, to_status=Status.CONFIRMED)
        appointment.refresh_from_db()
        return appointment


def complete_appointment(*, actor: User, appointment_id: int) -> Appointment:
    """CONFIRMED -> COMPLETED: only a paid / verified appointment can be completed."""
    with transaction.atomic():
        appointment = _load_appointment(appointment_id)
        _require(appointment.status, Status.COMPLETED, _actor_kinds(actor, appointment))
        now = clock.now()
        _cas(appointment, Status.CONFIRMED, status=Status.COMPLETED, completed_by=actor, completed_at=now, updated_at=now)
        _log(appointment, AppointmentHistory.Action.COMPLETED, actor, from_status=Status.CONFIRMED, to_status=Status.COMPLETED)
        appointment.refresh_from_db()
        return appointment
