from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import F, Func, Q

# Status values referenced from inside `class Meta`, where nested TextChoices are not in scope.
PENDING = "pending"
CONFIRMED = "confirmed"
COMPLETED = "completed"
CANCELLED = "cancelled"
ACTIVE = [PENDING, CONFIRMED]
ACTIVE_STATUSES = tuple(ACTIVE)  # appointments that occupy a slot


class TsTzRange(Func):
    """tstzrange(start_at, end_at): half-open [start_at, end_at) time range."""

    function = "tstzrange"
    output_field = DateTimeRangeField()


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = PENDING, "Pending"  # booked, not yet paid / verified at the clinic
        CONFIRMED = CONFIRMED, "Confirmed"  # patient arrived, offline payment taken
        COMPLETED = COMPLETED, "Completed"  # consultation finished (terminal)
        CANCELLED = CANCELLED, "Cancelled"  # terminal

    class Channel(models.TextChoices):
        ONLINE = "online", "Online"
        WALK_IN = "walk_in", "Walk-in"
        PHONE = "phone", "Phone"

    class CancellationReason(models.TextChoices):
        PATIENT_REQUEST = "patient_request", "Patient request"
        CLINIC_REQUEST = "clinic_request", "Clinic request"
        NO_SHOW = "no_show", "No-show"

    # PROTECT: a profile with appointments can never be deleted (deactivate the user instead).
    doctor = models.ForeignKey("accounts.DoctorProfile", on_delete=models.PROTECT, related_name="appointments")
    patient = models.ForeignKey("accounts.PatientProfile", on_delete=models.PROTECT, related_name="appointments")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=PENDING)
    reason_for_visit = models.TextField(blank=True)
    channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.ONLINE)
    booked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="appointments_booked")
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=20, choices=CancellationReason.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-start_at",)
        constraints = [
            models.CheckConstraint(condition=Q(end_at__gt=F("start_at")), name="appointments_end_after_start"),
            models.CheckConstraint(
                condition=~Q(status=CONFIRMED) | Q(confirmed_at__isnull=False),
                name="appointments_confirmed_has_timestamp",
            ),
            models.CheckConstraint(
                condition=~Q(status=COMPLETED) | Q(completed_at__isnull=False),
                name="appointments_completed_has_timestamp",
            ),
            models.CheckConstraint(
                condition=~Q(status=CANCELLED) | Q(cancelled_at__isnull=False),
                name="appointments_cancelled_has_timestamp",
            ),
            # THE double-booking guard. Two *active* (pending/confirmed) appointments of the
            # same doctor may never overlap in time. PostgreSQL enforces this itself, whichever
            # code path inserts the rows. Needs the btree_gist extension (migrations/0001).
            ExclusionConstraint(
                name="appointments_ex_doctor_no_overlap",
                expressions=[
                    (F("doctor"), RangeOperators.EQUAL),
                    (TsTzRange("start_at", "end_at"), RangeOperators.OVERLAPS),
                ],
                condition=Q(status__in=ACTIVE),
            ),
            # Fallback for a database without btree_gist (same start time only):
            # models.UniqueConstraint(
            #     fields=["doctor", "start_at"],
            #     condition=Q(status__in=ACTIVE),
            #     name="appointments_uq_active_doctor_slot",
            # ),
        ]
        indexes = [
            models.Index(fields=["doctor", "start_at"], name="appointments_doctor_start_idx"),
            models.Index(fields=["patient", "start_at"], name="appointments_patient_start_idx"),
        ]

    def __str__(self):
        return f"#{self.pk} {self.doctor_id} {self.start_at:%Y-%m-%d %H:%M} [{self.status}]"


class AppointmentHistory(models.Model):
    """Audit trail: one row per booking / reschedule / status change."""

    class Action(models.TextChoices):
        BOOKED = "booked", "Booked"
        RESCHEDULED = "rescheduled", "Rescheduled"
        CONFIRMED = CONFIRMED, "Confirmed"
        COMPLETED = COMPLETED, "Completed"
        CANCELLED = CANCELLED, "Cancelled"

    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name="history")
    action = models.CharField(max_length=12, choices=Action.choices)
    from_status = models.CharField(max_length=12, choices=Appointment.Status.choices, blank=True)
    to_status = models.CharField(max_length=12, choices=Appointment.Status.choices, blank=True)
    from_start_at = models.DateTimeField(null=True, blank=True)
    to_start_at = models.DateTimeField(null=True, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="appointment_changes")
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")
        verbose_name_plural = "appointment history"

    def __str__(self):
        return f"appt#{self.appointment_id} {self.action} by user#{self.changed_by_id}"


class Payment(models.Model):
    """Offline payment recorded by the receptionist when the patient arrives."""

    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        CARD = "card", "Card"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PAID = "paid", "Paid"
        REFUNDED = "refunded", "Refunded"

    appointment = models.OneToOneField(Appointment, on_delete=models.PROTECT, related_name="payment")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=10, choices=Method.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PAID)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments_received")
    paid_at = models.DateTimeField()
    refunded_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gte=0), name="appointments_payment_amount_non_negative"),
        ]

    def __str__(self):
        return f"{self.amount} for appt#{self.appointment_id} ({self.status})"
