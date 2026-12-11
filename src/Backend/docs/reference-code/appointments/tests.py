"""Domain-level tests for the booking rules, the state machine and schedule changes (PostgreSQL only).

TransactionTestCase (not TestCase) is required for the concurrency tests:
TestCase wraps each test in a transaction, so other threads / connections
could not see the fixture rows.
"""
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from decimal import Decimal
from unittest.mock import patch

from django.db import IntegrityError, connection, connections
from django.db.models import Q, UniqueConstraint
from django.test import TransactionTestCase

from accounts.models import DoctorProfile, PatientProfile, User
from appointments import availability, services
from appointments.exceptions import (
    BookingTooFarAhead,
    BookingTooSoon,
    CancellationCutoffPassed,
    DoctorNotBookable,
    Forbidden,
    InvalidStatusTransition,
    PatientRequired,
    ProfileIncomplete,
    ScheduleConflict,
    SlotAlreadyBooked,
    SlotNotAvailable,
)
from appointments.models import Appointment, AppointmentHistory, Payment
from core.exceptions import DomainError
from schedules import services as schedule_services
from schedules.models import ScheduleOverride
from specialties.models import Specialty

UTC = dt_timezone.utc
FRI_0800 = datetime(2030, 3, 1, 8, 0, tzinfo=UTC)  # the frozen "now": a Friday
MONDAY = date(2030, 3, 4)
M30 = timedelta(minutes=30)
Status, History = Appointment.Status, AppointmentHistory.Action
NOW = "appointments.clock.now"  # every scheduling decision reads the clock through this function


def at(hour, minute=0, day=4):
    """A UTC instant in March 2030 (the clinic time zone in these tests is UTC)."""
    return datetime(2030, 3, day, hour, minute, tzinfo=UTC)


def make_user(username, role):
    return User.objects.create_user(username=username, email=f"{username}@example.test", password="S3cure-pass-123", role=role)


def make_patient(username):
    return PatientProfile.objects.create(
        user=make_user(username, User.Role.PATIENT),
        date_of_birth=date(1995, 6, 15),
        gender=PatientProfile.Gender.OTHER,
        address="12 Nile St",
        emergency_contact_name="Sam Smith",
        emergency_contact_phone="01000000000",
    )


def make_doctor(username, *, approved=True, accepting=True, weekday=1):
    profile = DoctorProfile.objects.create(
        user=make_user(username, User.Role.DOCTOR),
        specialty=Specialty.objects.get_or_create(name="General Medicine")[0],
        consultation_fee=Decimal("200.00"),
        slot_duration_minutes=30,
        approval_status=(
            DoctorProfile.ApprovalStatus.APPROVED if approved else DoctorProfile.ApprovalStatus.PENDING
        ),
        is_accepting_appointments=accepting,
    )
    schedule_services.replace_weekly_schedule(
        profile, slot_duration_minutes=30, windows=[{"weekday": weekday, "start_time": time(9, 0), "end_time": time(12, 0)}]
    )
    return profile


def outcome(call):
    """Run a service call and reduce it to ("ok", id) or ("error", error code)."""
    try:
        appointment = call()
        return "ok", appointment.pk
    except DomainError as exc:
        return "error", exc.code


def _constraint(name):
    return next(constraint for constraint in Appointment._meta.constraints if constraint.name == name)


class DomainTestCase(TransactionTestCase):
    """Freezes the scheduling clock and lets several callables hit the database at the same instant."""

    now = FRI_0800

    def setUp(self):
        patcher = patch(NOW, return_value=self.now)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _run_simultaneously(self, jobs):
        barrier = threading.Barrier(len(jobs))

        def wrapped(job):
            barrier.wait(timeout=20)
            try:
                return job()
            finally:
                connections["default"].close()  # every thread owns its own connection

        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            return [future.result() for future in [pool.submit(wrapped, job) for job in jobs]]

    def _bookers(self, doctor, count, prefix, start_at):
        patients = [make_patient(f"{prefix}{i}") for i in range(count)]
        return [
            lambda p=p, s=start_at: outcome(lambda: services.book_appointment(actor=p.user, doctor_id=doctor.pk, start_at=s))
            for p in patients
        ]


# ===========================================================================
# The crucial requirement: two patients can never hold the same slot
# ===========================================================================
class BookingConcurrencyTests(DomainTestCase):
    def test_only_one_of_12_simultaneous_bookings_for_the_same_slot_succeeds(self):
        doctor = make_doctor("doc1")

        results = self._run_simultaneously(self._bookers(doctor, 12, "p", at(9)))

        codes = Counter(kind if kind == "ok" else code for kind, code in results)
        self.assertEqual(codes["ok"], 1, results)
        self.assertEqual(codes[SlotAlreadyBooked.code], 11, results)
        self.assertEqual(Appointment.objects.filter(doctor=doctor).count(), 1)

    def test_all_simultaneous_bookings_for_different_slots_succeed(self):
        doctor = make_doctor("doc2")
        starts = [at(9), at(9, 30), at(10), at(10, 30), at(11), at(11, 30)]
        jobs = [job for start in starts for job in self._bookers(doctor, 1, f"q{start.hour}{start.minute}", start)]

        results = self._run_simultaneously(jobs)

        self.assertEqual([kind for kind, _ in results], ["ok"] * len(starts), results)

    def test_database_guard_alone_still_prevents_double_booking(self):
        """If the row lock were ever forgotten, the constraint is still the last line of defence."""
        doctor = make_doctor("doc3")

        def without_lock(doctor_id):  # same query, no FOR UPDATE
            return DoctorProfile.objects.select_related("user").get(pk=doctor_id)

        with patch.object(services, "_lock_doctor", without_lock):
            results = self._run_simultaneously(self._bookers(doctor, 12, "r", at(9)))

        codes = Counter(kind if kind == "ok" else code for kind, code in results)
        self.assertEqual((codes["ok"], codes[SlotAlreadyBooked.code]), (1, 11), results)

    def test_database_guard_rejects_overlap_with_no_lock_and_no_service_checks(self):
        """Even a raw INSERT that skips every application-level check is rejected."""
        doctor, other_doctor = make_doctor("doc4"), make_doctor("doc5")
        p1, p2 = make_patient("a"), make_patient("b")
        Appointment.objects.create(doctor=doctor, patient=p1, start_at=at(9), end_at=at(9) + M30, booked_by=p1.user)

        # 09:10-09:40 is NOT the same start time, but it overlaps 09:00-09:30.
        with self.assertRaises(IntegrityError) as ctx:
            Appointment.objects.create(doctor=doctor, patient=p2, start_at=at(9, 10), end_at=at(9, 40), booked_by=p2.user)
        self.assertEqual(ctx.exception.__cause__.diag.constraint_name, "appointments_ex_doctor_no_overlap")
        self.assertEqual(ctx.exception.__cause__.sqlstate, "23P01")  # exclusion_violation

        # Same time but a different doctor is fine.
        Appointment.objects.create(doctor=other_doctor, patient=p2, start_at=at(9), end_at=at(9) + M30, booked_by=p2.user)
        # Back-to-back slots [09:00,09:30) and [09:30,10:00) do not overlap.
        Appointment.objects.create(doctor=doctor, patient=p2, start_at=at(9, 30), end_at=at(10), booked_by=p2.user)

    def test_fallback_guard_when_btree_gist_is_unavailable(self):
        """The documented fallback (a conditional unique index) covers the same start time only."""
        exclusion = _constraint("appointments_ex_doctor_no_overlap")
        fallback = UniqueConstraint(
            fields=["doctor", "start_at"], condition=Q(status__in=["pending", "confirmed"]), name="appointments_uq_active_doctor_slot"
        )
        with connection.schema_editor() as editor:
            editor.remove_constraint(Appointment, exclusion)
            editor.add_constraint(Appointment, fallback)
        try:
            doctor = make_doctor("doc6")
            p1, p2, p3 = make_patient("c"), make_patient("d"), make_patient("e")
            Appointment.objects.create(doctor=doctor, patient=p1, start_at=at(9), end_at=at(9) + M30, booked_by=p1.user)
            with self.assertRaises(IntegrityError) as ctx:
                Appointment.objects.create(doctor=doctor, patient=p2, start_at=at(9), end_at=at(9) + M30, booked_by=p2.user)
            self.assertEqual(ctx.exception.__cause__.diag.constraint_name, "appointments_uq_active_doctor_slot")
            self.assertEqual(ctx.exception.__cause__.sqlstate, "23505")  # unique_violation
            # Limitation of the fallback: another start time that still overlaps is accepted.
            Appointment.objects.create(doctor=doctor, patient=p3, start_at=at(9, 10), end_at=at(9, 40), booked_by=p3.user)
        finally:
            # PostgreSQL validates existing rows when a constraint is added: remove the overlaps first.
            Appointment.objects.all().delete()
            with connection.schema_editor() as editor:
                editor.remove_constraint(Appointment, fallback)
                editor.add_constraint(Appointment, exclusion)

    def test_cancelled_appointment_frees_its_slot(self):
        doctor = make_doctor("doc7")
        p1, p2 = make_patient("f"), make_patient("g")

        first = services.book_appointment(actor=p1.user, doctor_id=doctor.pk, start_at=at(9))
        cancelled = services.cancel_appointment(actor=p1.user, appointment_id=first.pk)  # returns a refreshed object
        second = services.book_appointment(actor=p2.user, doctor_id=doctor.pk, start_at=at(9))

        self.assertEqual((cancelled.status, second.status), (Status.CANCELLED, Status.PENDING))
        self.assertEqual(Appointment.objects.filter(doctor=doctor).count(), 2)  # history is kept


# ===========================================================================
# Booking rules
# ===========================================================================
class BookingRuleTests(DomainTestCase):
    def test_slot_must_be_exactly_on_the_doctor_grid(self):
        doctor, patient = make_doctor("grid"), make_patient("gridp")
        for label, bad in [
            ("off the 30-minute grid", at(9, 10)),
            ("window ends at 12:00", at(12)),
            ("outside working hours", at(13)),
            ("Tuesday: no weekly row", at(9, day=5)),
        ]:
            with self.subTest(label), self.assertRaises(SlotNotAvailable):
                services.book_appointment(actor=patient.user, doctor_id=doctor.pk, start_at=bad)

        appointment = services.book_appointment(actor=patient.user, doctor_id=doctor.pk, start_at=at(11, 30))
        self.assertEqual((appointment.start_at, appointment.end_at), (at(11, 30), at(12)))  # end is derived server-side

    def test_lead_time_and_booking_horizon(self):
        doctor, patient = make_doctor("lead"), make_patient("leadp")
        book = lambda start: services.book_appointment(actor=patient.user, doctor_id=doctor.pk, start_at=start)

        with patch(NOW, return_value=at(8)):  # Monday 08:00
            with self.assertRaises(BookingTooSoon):
                book(at(9))  # only 1 hour ahead
            self.assertEqual(book(at(10)).start_at, at(10))  # exactly 2 hours ahead is allowed

        with patch(NOW, return_value=datetime(2030, 4, 1, 8, 0, tzinfo=UTC)):
            with self.assertRaises(BookingTooFarAhead):
                book(datetime(2030, 5, 6, 9, 0, tzinfo=UTC))  # 35 days ahead

    def test_day_off_and_custom_hours_overrides(self):
        doctor, patient = make_doctor("override"), make_patient("overridep")
        book = lambda start: services.book_appointment(actor=patient.user, doctor_id=doctor.pk, start_at=start)

        override = ScheduleOverride.objects.create(
            doctor=doctor, date=MONDAY, kind=ScheduleOverride.Kind.DAY_OFF, reason="Conference"
        )
        with self.assertRaises(SlotNotAvailable):
            book(at(9))

        override.kind = ScheduleOverride.Kind.CUSTOM_HOURS
        override.start_time, override.end_time = time(14, 0), time(16, 0)
        override.save()
        with self.assertRaises(SlotNotAvailable):
            book(at(9))
        self.assertEqual(book(at(14, 30)).end_at, at(15))

    def test_only_approved_accepting_doctors_can_be_booked(self):
        patient = make_patient("gatep")
        for doctor in (make_doctor("pendingdoc", approved=False), make_doctor("pauseddoc", accepting=False)):
            with self.subTest(doctor=doctor.pk), self.assertRaises(DoctorNotBookable):
                services.book_appointment(actor=patient.user, doctor_id=doctor.pk, start_at=at(9))

    def test_who_may_book_and_for_whom(self):
        doctor = make_doctor("roles")
        patient_a, patient_b = make_patient("alice"), make_patient("bob")
        receptionist = make_user("reception", User.Role.RECEPTIONIST)

        with self.assertRaises(Forbidden):  # doctors never book
            services.book_appointment(actor=doctor.user, doctor_id=doctor.pk, start_at=at(9))
        with self.assertRaises(PatientRequired):  # staff must say for whom
            services.book_appointment(actor=receptionist, doctor_id=doctor.pk, start_at=at(9))

        walk_in = services.book_appointment(
            actor=receptionist, doctor_id=doctor.pk, start_at=at(9), patient_id=patient_b.user_id,
            channel=Appointment.Channel.WALK_IN,
        )
        self.assertEqual(
            (walk_in.patient_id, walk_in.channel, walk_in.booked_by_id),
            (patient_b.pk, Appointment.Channel.WALK_IN, receptionist.pk),
        )

        mine = services.book_appointment(  # a patient cannot book for somebody else
            actor=patient_a.user, doctor_id=doctor.pk, start_at=at(9, 30), patient_id=patient_b.user_id
        )
        self.assertEqual(mine.patient_id, patient_a.pk)

    def test_patient_with_an_incomplete_profile_cannot_book(self):
        doctor = make_doctor("profilegate")
        patient = make_user("newpatient", User.Role.PATIENT)
        with self.assertRaises(ProfileIncomplete):
            services.book_appointment(actor=patient, doctor_id=doctor.pk, start_at=at(9))

    def test_list_day_slots_and_next_available(self):
        doctor, patient = make_doctor("list"), make_patient("listp")

        slots = availability.list_day_slots(doctor, MONDAY)
        self.assertEqual([slot["start_at"] for slot in slots], [at(9), at(9, 30), at(10), at(10, 30), at(11), at(11, 30)])
        self.assertTrue(all(slot["status"] == "available" for slot in slots))
        self.assertEqual(availability.next_available_at(doctor), at(9))

        services.book_appointment(actor=patient.user, doctor_id=doctor.pk, start_at=at(9))
        self.assertEqual(
            [slot["status"] for slot in availability.list_day_slots(doctor, MONDAY)],
            ["booked", "available", "available", "available", "available", "available"],
        )
        self.assertEqual(availability.next_available_at(doctor), at(9, 30))
        self.assertEqual(availability.list_day_slots(doctor, date(2030, 3, 5)), [])  # Tuesday

    def test_slots_in_the_past_are_reported_as_past(self):
        doctor = make_doctor("past")
        with patch(NOW, return_value=at(9, 15)):  # Monday 09:15: with a 2-hour lead time, 11:00 is already out
            statuses = [slot["status"] for slot in availability.list_day_slots(doctor, MONDAY)]
        self.assertEqual(statuses, ["past"] * 5 + ["available"])


# ===========================================================================
# Status transitions
# ===========================================================================
class AppointmentLifecycleTests(DomainTestCase):
    def setUp(self):
        super().setUp()
        self.doctor = make_doctor("lifecycle")
        self.patient = make_patient("lifecyclep")
        self.receptionist = make_user("reception", User.Role.RECEPTIONIST)

    def book(self, start_at=at(9), patient=None):
        patient = patient or self.patient
        return services.book_appointment(actor=patient.user, doctor_id=self.doctor.pk, start_at=start_at)

    def confirm(self, appointment, actor=None):
        return services.confirm_appointment(actor=actor or self.receptionist, appointment_id=appointment.pk)

    def test_full_lifecycle_and_audit_trail(self):
        appointment = self.book()

        confirmed = services.confirm_appointment(
            actor=self.receptionist, appointment_id=appointment.pk, amount=Decimal("250.00"), method=Payment.Method.CARD
        )
        self.assertEqual(confirmed.status, Status.CONFIRMED)
        self.assertEqual(confirmed.confirmed_by_id, self.receptionist.pk)
        payment = Payment.objects.get(appointment=appointment)
        self.assertEqual(
            (payment.amount, payment.method, payment.received_by_id),
            (Decimal("250.00"), Payment.Method.CARD, self.receptionist.pk),
        )

        completed = services.complete_appointment(actor=self.doctor.user, appointment_id=appointment.pk)
        self.assertEqual((completed.status, completed.completed_by_id), (Status.COMPLETED, self.doctor.user_id))

        self.assertEqual(list(appointment.history.values_list("action", flat=True)), ["booked", "confirmed", "completed"])
        for forbidden in (
            lambda: services.cancel_appointment(actor=self.receptionist, appointment_id=appointment.pk),
            lambda: self.confirm(appointment),
            lambda: services.reschedule_appointment(actor=self.receptionist, appointment_id=appointment.pk, new_start_at=at(10)),
        ):
            with self.assertRaises(InvalidStatusTransition):
                forbidden()

    def test_invalid_transitions_and_unauthorized_actors_are_rejected(self):
        appointment = self.book()

        with self.assertRaises(Forbidden):  # a patient cannot confirm their own appointment
            self.confirm(appointment, actor=self.patient.user)
        with self.assertRaises(Forbidden):  # doctors never take payment
            self.confirm(appointment, actor=self.doctor.user)
        with self.assertRaises(InvalidStatusTransition):  # must be confirmed (paid) before it can be completed
            services.complete_appointment(actor=self.receptionist, appointment_id=appointment.pk)

        self.confirm(appointment)
        with self.assertRaises(Forbidden):  # once confirmed, the patient can neither cancel ...
            services.cancel_appointment(actor=self.patient.user, appointment_id=appointment.pk)
        with self.assertRaises(InvalidStatusTransition):  # ... nor reschedule (not pending any more)
            services.reschedule_appointment(actor=self.patient.user, appointment_id=appointment.pk, new_start_at=at(10))

    def test_simultaneous_confirm_creates_exactly_one_payment(self):
        appointment = self.book()
        staff = [make_user(f"rec{i}", User.Role.RECEPTIONIST) for i in range(4)]

        results = self._run_simultaneously(
            [lambda s=s: outcome(lambda: self.confirm(appointment, actor=s)) for s in staff]
        )

        self.assertEqual(Counter(kind for kind, _ in results)["ok"], 1, results)
        self.assertEqual(Payment.objects.filter(appointment=appointment).count(), 1)

    def test_patient_cutoff_does_not_apply_to_staff(self):
        appointment = self.book()

        with patch(NOW, return_value=at(8)):  # Monday 08:00: one hour before the appointment
            with self.assertRaises(CancellationCutoffPassed):
                services.cancel_appointment(actor=self.patient.user, appointment_id=appointment.pk)
            with self.assertRaises(CancellationCutoffPassed):
                services.reschedule_appointment(actor=self.patient.user, appointment_id=appointment.pk, new_start_at=at(11))
            moved = services.reschedule_appointment(actor=self.receptionist, appointment_id=appointment.pk, new_start_at=at(11))

        self.assertEqual(moved.start_at, at(11))

    def test_reschedule_frees_old_slot_and_is_atomic_on_conflict(self):
        other = make_patient("otherp")
        first = self.book(at(9))
        self.book(at(10), patient=other)

        with self.assertRaises(SlotAlreadyBooked):
            services.reschedule_appointment(actor=self.patient.user, appointment_id=first.pk, new_start_at=at(10))
        first.refresh_from_db()
        self.assertEqual(first.start_at, at(9))  # nothing changed

        moved = services.reschedule_appointment(actor=self.patient.user, appointment_id=first.pk, new_start_at=at(11))
        self.assertEqual((moved.start_at, moved.end_at, moved.status), (at(11), at(11, 30), Status.PENDING))
        self.assertEqual(self.book(at(9), patient=other).start_at, at(9))  # the old slot is free again

        change = first.history.get(action=History.RESCHEDULED)
        self.assertEqual((change.from_start_at, change.to_start_at), (at(9), at(11)))

    def test_cancelling_a_confirmed_appointment_refunds_the_payment(self):
        appointment = self.book()
        self.confirm(appointment)

        cancelled = services.cancel_appointment(actor=self.receptionist, appointment_id=appointment.pk)

        self.assertEqual(
            (cancelled.status, cancelled.cancellation_reason), (Status.CANCELLED, Appointment.CancellationReason.CLINIC_REQUEST)
        )
        self.assertEqual(appointment.payment.status, Payment.Status.REFUNDED)
        self.assertEqual(self.book(at(9)).status, Status.PENDING)  # slot released

    def test_allowed_actions_follow_the_state_machine(self):
        appointment = self.book()
        outsider = make_patient("stranger")

        self.assertEqual(services.allowed_actions(appointment, self.patient.user), ["reschedule", "cancel"])
        self.assertEqual(services.allowed_actions(appointment, self.receptionist), ["confirm", "reschedule", "cancel"])
        self.assertEqual(services.allowed_actions(appointment, self.doctor.user), ["cancel"])
        self.assertEqual(services.allowed_actions(appointment, outsider.user), [])

        with patch(NOW, return_value=at(8)):  # inside the cancellation cutoff
            self.assertEqual(services.allowed_actions(appointment, self.patient.user), [])
            self.assertEqual(services.allowed_actions(appointment, self.receptionist), ["confirm", "reschedule", "cancel"])

        confirmed = self.confirm(appointment)  # a refreshed instance: allowed_actions() reads the object it is given
        self.assertEqual(services.allowed_actions(confirmed, self.patient.user), [])
        self.assertEqual(services.allowed_actions(confirmed, self.receptionist), ["complete", "cancel"])
        self.assertEqual(services.allowed_actions(confirmed, self.doctor.user), ["complete"])


# ===========================================================================
# Schedule changes must not orphan existing bookings
# ===========================================================================
class ScheduleChangeTests(DomainTestCase):
    def test_schedule_changes_that_would_orphan_a_booking_are_rejected(self):
        doctor, patient = make_doctor("sched"), make_patient("schedp")
        booked = services.book_appointment(actor=patient.user, doctor_id=doctor.pk, start_at=at(9))

        tuesday_only = {"weekday": 2, "start_time": time(9, 0), "end_time": time(12, 0)}
        with self.assertRaises(ScheduleConflict) as ctx:
            schedule_services.replace_weekly_schedule(doctor, slot_duration_minutes=30, windows=[tuesday_only])
        self.assertEqual(ctx.exception.extra["appointment_ids"], [booked.pk])
        self.assertEqual(doctor.weekly_schedules.filter(weekday=1).count(), 1)  # rolled back

        shorter_monday = {"weekday": 1, "start_time": time(10, 0), "end_time": time(12, 0)}
        with self.assertRaises(ScheduleConflict):
            schedule_services.replace_weekly_schedule(doctor, slot_duration_minutes=30, windows=[shorter_monday])

        longer = {"weekday": 1, "start_time": time(8, 0), "end_time": time(13, 0)}
        schedule_services.replace_weekly_schedule(doctor, slot_duration_minutes=30, windows=[longer, tuesday_only])
        self.assertEqual(doctor.weekly_schedules.count(), 2)

        with self.assertRaises(ScheduleConflict):  # a day off on a day that still has a booking
            schedule_services.add_override(doctor, date=MONDAY, kind=ScheduleOverride.Kind.DAY_OFF, reason="Conference")
        free_day = date(2030, 3, 11)
        schedule_services.add_override(doctor, date=free_day, kind=ScheduleOverride.Kind.DAY_OFF)
        self.assertEqual(availability.list_day_slots(doctor, free_day), [])
