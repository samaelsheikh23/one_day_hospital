"""Appointment lifecycle. Every transition locks the row, validates, records
history and notifies — views stay thin and the rules live here.

pending --(payment)--> confirmed --> completed
pending / confirmed --> cancelled        (slot is released automatically: the
                                          exclusion constraint only covers
                                          pending/confirmed rows)
"""

import datetime as dt
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import DoctorProfile, User
from core.exceptions import Conflict, InvalidTransition, SlotUnavailable
from core.services import get_setting
from notifications import services as notifications
from notifications.models import Notification
from schedules.services import check_slot_bookable

from .models import Appointment, AppointmentHistory, Payment

EXCLUSION_VIOLATION = '23P01'


def _fmt(dt_value):
    return timezone.localtime(dt_value).strftime('%a %d %b %Y, %I:%M %p')


def _record(appt, action, by, *, from_status='', to_status='', from_start=None, to_start=None, note=''):
    return AppointmentHistory.objects.create(
        appointment=appt, action=action, changed_by=by, from_status=from_status,
        to_status=to_status, from_start_at=from_start, to_start_at=to_start, note=note,
    )


def _notify(appt, kind, title, message, *, actor, patient=True, doctor=True, staff=False):
    recipients = []
    if patient:
        recipients.append(appt.patient.user)
    if doctor:
        recipients.append(appt.doctor.user)
    if staff:
        recipients.extend(notifications.staff_recipients())
    recipients = [u for u in recipients if u.pk != actor.pk]
    notifications.notify(recipients, kind, title, message, appointment=appt)


def _lock(appt):
    return (Appointment.objects.select_for_update()
            .select_related('patient__user', 'doctor__user', 'doctor__specialty')
            .get(pk=appt.pk))


def _save_or_conflict(appt):
    """Save inside a savepoint; the DB constraint is the final word on double booking."""
    try:
        with transaction.atomic():
            appt.save()
    except IntegrityError as exc:
        if getattr(exc.__cause__, 'sqlstate', None) == EXCLUSION_VIOLATION:
            raise SlotUnavailable() from exc
        raise


def _check_doctor_bookable(doctor):
    user = doctor.user
    if (doctor.approval_status != DoctorProfile.Approval.APPROVED
            or not doctor.is_accepting_appointments
            or user.status != User.Status.ACTIVE or user.deleted_at is not None):
        raise ValidationError({'doctor': 'This doctor is not accepting appointments.'})


def _check_window(start_at):
    limit = timezone.localdate() + dt.timedelta(days=get_setting('booking_window_days'))
    if timezone.localtime(start_at).date() > limit:
        raise ValidationError({'start_at': 'This date is beyond the booking window.'})


def _check_patient_free(patient, start_at, end_at, exclude_id=None):
    clash = Appointment.objects.filter(
        patient=patient, status__in=Appointment.ACTIVE_STATUSES,
        start_at__lt=end_at, end_at__gt=start_at,
    )
    if exclude_id:
        clash = clash.exclude(pk=exclude_id)
    if clash.exists():
        raise Conflict('This patient already has an appointment at that time.')


@transaction.atomic
def book_appointment(*, patient, doctor, start_at, booked_by, reason_for_visit='',
                     visit_type=Appointment.VisitType.NEW):
    if patient.user.status != User.Status.ACTIVE or patient.user.deleted_at is not None:
        raise ValidationError({'patient': 'This patient account is not active.'})
    _check_doctor_bookable(doctor)
    _check_window(start_at)
    slot = check_slot_bookable(doctor, start_at)
    _check_patient_free(patient, slot['start_at'], slot['end_at'])

    appt = Appointment(
        patient=patient, doctor=doctor, start_at=slot['start_at'], end_at=slot['end_at'],
        status=Appointment.Status.PENDING, visit_type=visit_type, reason_for_visit=reason_for_visit,
        channel=(Appointment.Channel.ONLINE if booked_by.role == User.Role.PATIENT
                 else Appointment.Channel.RECEPTION),
        booked_by=booked_by,
    )
    _save_or_conflict(appt)
    _record(appt, AppointmentHistory.Action.CREATED, booked_by,
            to_status=appt.status, to_start=appt.start_at,
            note='Booking created · Pending / Unpaid')

    who = patient.user.display_name
    when = _fmt(appt.start_at)
    _notify(appt, Notification.Kind.BOOKING, 'New appointment booked',
            f'{who} booked with Dr. {doctor.user.display_name} on {when}.',
            actor=booked_by, staff=booked_by.role == User.Role.PATIENT)
    notifications.email_user(
        patient.user, 'Your appointment request',
        f'Your appointment with Dr. {doctor.user.display_name} on {when} was received. '
        'Reception confirms it when you arrive and pay the consultation fee at the hospital.')
    return appt


@transaction.atomic
def collect_payment_and_confirm(appt, *, by, method=Payment.Method.CASH, amount=None, notes=''):
    appt = _lock(appt)
    if appt.status != Appointment.Status.PENDING:
        raise InvalidTransition('Only pending appointments can be confirmed.')
    if hasattr(appt, 'payment'):
        raise Conflict('A payment is already recorded for this appointment.')
    amount = Decimal(amount) if amount is not None else appt.doctor.consultation_fee
    now = timezone.now()

    Payment.objects.create(
        appointment=appt, amount=amount, method=method,
        status=Payment.Status.PAID, received_by=by, paid_at=now, notes=notes,
    )
    appt.status = Appointment.Status.CONFIRMED
    appt.confirmed_at, appt.confirmed_by = now, by
    appt.save()
    _record(appt, AppointmentHistory.Action.CONFIRMED, by,
            from_status=Appointment.Status.PENDING, to_status=appt.status,
            note=f'EGP {amount} received ({method})')

    _notify(appt, Notification.Kind.PAYMENT, 'Offline payment received',
            f'EGP {amount} · {appt.patient.user.display_name} · recorded by {by.display_name}.',
            actor=by, patient=False, doctor=False, staff=True)
    _notify(appt, Notification.Kind.BOOKING, 'Appointment confirmed',
            f'Your visit with Dr. {appt.doctor.user.display_name} is confirmed for '
            f'{_fmt(appt.start_at)}.', actor=by, doctor=True, patient=True)
    notifications.email_user(
        appt.patient.user, 'Appointment confirmed',
        f'Your appointment with Dr. {appt.doctor.user.display_name} on {_fmt(appt.start_at)} '
        'is confirmed. Please arrive 15 minutes early.')
    return appt


@transaction.atomic
def reschedule(appt, *, new_start_at, by, note=''):
    appt = _lock(appt)
    if not appt.is_live:
        raise InvalidTransition('Completed and cancelled appointments are read-only.')
    if new_start_at == appt.start_at:
        raise ValidationError({'start_at': 'Choose a different time.'})
    _check_doctor_bookable(appt.doctor)
    _check_window(new_start_at)
    slot = check_slot_bookable(appt.doctor, new_start_at, exclude_appointment_id=appt.pk)
    _check_patient_free(appt.patient, slot['start_at'], slot['end_at'], exclude_id=appt.pk)

    old_start = appt.start_at
    appt.start_at, appt.end_at = slot['start_at'], slot['end_at']
    _save_or_conflict(appt)
    _record(appt, AppointmentHistory.Action.RESCHEDULED, by,
            from_status=appt.status, to_status=appt.status,
            from_start=old_start, to_start=appt.start_at, note=note)

    _notify(appt, Notification.Kind.BOOKING, 'Appointment rescheduled',
            f"{appt.patient.user.display_name}'s visit moved from {_fmt(old_start)} "
            f'to {_fmt(appt.start_at)}.', actor=by, staff=by.role == User.Role.PATIENT)
    notifications.email_user(
        appt.patient.user, 'Appointment rescheduled',
        f'Your visit with Dr. {appt.doctor.user.display_name} is now {_fmt(appt.start_at)}.')
    return appt


@transaction.atomic
def cancel(appt, *, by, reason, note='', refund=False):
    appt = _lock(appt)
    if not appt.is_live:
        raise InvalidTransition('Completed and cancelled appointments are read-only.')
    previous = appt.status
    now = timezone.now()
    appt.status = Appointment.Status.CANCELLED
    appt.cancelled_at, appt.cancelled_by, appt.cancellation_reason = now, by, reason
    appt.save()
    _record(appt, AppointmentHistory.Action.CANCELLED, by, from_status=previous,
            to_status=appt.status, note=note or appt.get_cancellation_reason_display())

    payment = Payment.objects.filter(appointment=appt).first()
    if refund and payment and payment.status == Payment.Status.PAID:
        payment.status, payment.refunded_at = Payment.Status.REFUNDED, now
        payment.save()
        _record(appt, AppointmentHistory.Action.REFUNDED, by,
                from_status=appt.status, to_status=appt.status,
                note=f'EGP {payment.amount} refunded')

    _notify(appt, Notification.Kind.BOOKING, 'Appointment cancelled',
            f"{appt.patient.user.display_name}'s visit with Dr. {appt.doctor.user.display_name} "
            f'on {_fmt(appt.start_at)} was cancelled.', actor=by,
            staff=by.role == User.Role.PATIENT)
    # A rollback removes the in-app alerts. Delay the email until the same commit succeeds.
    patient = appt.patient.user
    message = f'Your visit on {_fmt(appt.start_at)} was cancelled.'
    transaction.on_commit(lambda: notifications.email_user(patient, 'Appointment cancelled', message))
    return appt


@transaction.atomic
def complete(appt, *, by):
    appt = _lock(appt)
    if appt.status != Appointment.Status.CONFIRMED:
        raise InvalidTransition(
            'Only confirmed appointments can be marked completed.')
    appt.status = Appointment.Status.COMPLETED
    appt.completed_at, appt.completed_by = timezone.now(), by
    appt.save()
    _record(appt, AppointmentHistory.Action.COMPLETED, by,
            from_status=Appointment.Status.CONFIRMED, to_status=appt.status,
            note='Consultation completed')
    _notify(appt, Notification.Kind.BOOKING, 'Visit completed',
            f'Your visit with Dr. {appt.doctor.user.display_name} is now in your history.',
            actor=by, doctor=False)
    return appt
