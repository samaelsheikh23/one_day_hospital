from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.db import models
from django.db.models import Func, Q


class TsTzRange(Func):
    function = 'TSTZRANGE'
    output_field = DateTimeRangeField()


class Appointment(models.Model):

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        CONFIRMED = 'confirmed', 'Confirmed'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    class VisitType(models.TextChoices):
        NEW = 'new', 'New Consultation'
        FOLLOW_UP = 'follow_up', 'Follow-up Consultation'
        URGENT = 'urgent', 'Walk-in Urgent'

    # Where the booking was made. All visits take place at the clinic.
    class Channel(models.TextChoices):
        ONLINE = 'online', 'Online'
        RECEPTION = 'reception', 'Reception'

    class CancellationReason(models.TextChoices):
        PATIENT_REQUEST = 'patient_request', 'Patient requested cancellation'
        DOCTOR_REQUEST = 'doctor_request', 'Doctor unavailable'
        HOSPITAL = 'hospital', 'Hospital request'
        NO_SHOW = 'no_show', 'Patient did not arrive'
        OTHER = 'other', 'Other'

    ACTIVE_STATUSES = (Status.PENDING, Status.CONFIRMED)

    patient = models.ForeignKey(
        'accounts.PatientProfile', on_delete=models.PROTECT, related_name='appointments'
    )
    doctor = models.ForeignKey(
        'accounts.DoctorProfile', on_delete=models.PROTECT, related_name='appointments'
    )
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    visit_type = models.CharField(max_length=12, choices=VisitType.choices, default=VisitType.NEW)
    reason_for_visit = models.TextField(blank=True)
    channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.ONLINE)

    booked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+'
    )
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(
        max_length=20, choices=CancellationReason.choices, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_at']
        indexes = [
            models.Index(fields=['doctor', 'start_at'], name='appointments_doctor_start_idx'),
            models.Index(fields=['patient', 'start_at'], name='appointments_patient_start_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=models.F('start_at')),
                name='appointments_end_after_start',
            ),
            models.CheckConstraint(
                condition=~Q(status='confirmed') | Q(confirmed_at__isnull=False),
                name='appointments_confirmed_has_timestamp',
            ),
            models.CheckConstraint(
                condition=~Q(status='completed') | Q(completed_at__isnull=False),
                name='appointments_completed_has_timestamp',
            ),
            models.CheckConstraint(
                condition=~Q(status='cancelled') | Q(cancelled_at__isnull=False),
                name='appointments_cancelled_has_timestamp',
            ),
            # The double-booking guard: one doctor cannot have two live
            # (pending/confirmed) appointments whose time ranges overlap.
            ExclusionConstraint(
                name='appointments_ex_doctor_no_overlap',
                expressions=[
                    ('doctor', RangeOperators.EQUAL),
                    (TsTzRange('start_at', 'end_at', RangeBoundary()), RangeOperators.OVERLAPS),
                ],
                condition=Q(status__in=['pending', 'confirmed']),
            ),
        ]

    @property
    def code(self):
        return f'APT-{self.pk:06d}'

    @property
    def is_live(self):
        return self.status in self.ACTIVE_STATUSES

    def __str__(self):
        return self.code


class AppointmentHistory(models.Model):
    """Audit trail: every state change, who made it and when."""

    class Action(models.TextChoices):
        CREATED = 'created', 'Created'
        CONFIRMED = 'confirmed', 'Confirmed'
        RESCHEDULED = 'rescheduled', 'Rescheduled'
        CANCELLED = 'cancelled', 'Cancelled'
        COMPLETED = 'completed', 'Completed'
        REFUNDED = 'refunded', 'Refunded'

    appointment = models.ForeignKey(
        Appointment, on_delete=models.CASCADE, related_name='history'
    )
    action = models.CharField(max_length=12, choices=Action.choices)
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12, blank=True)
    from_start_at = models.DateTimeField(null=True, blank=True)
    to_start_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']


class Payment(models.Model):
    """Offline (cash / POS at reception) payment for an appointment."""

    class Method(models.TextChoices):
        CASH = 'cash', 'Cash'
        CARD = 'card', 'Card (POS)'

    class Status(models.TextChoices):
        PAID = 'paid', 'Paid'
        REFUNDED = 'refunded', 'Refunded'

    appointment = models.OneToOneField(
        Appointment, on_delete=models.PROTECT, related_name='payment'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.CASH)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PAID)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+'
    )
    paid_at = models.DateTimeField()
    refunded_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gte=0), name='appointments_payment_amount_non_negative'
            ),
        ]

    @property
    def receipt_number(self):
        return f'REC-{self.paid_at.year}-{self.pk:04d}'


class VisitRecord(models.Model):
    """The doctor's clinical notes for a visit (shown in the patient's medical record)."""

    appointment = models.OneToOneField(
        Appointment, on_delete=models.CASCADE, related_name='record'
    )
    diagnosis = models.TextField(blank=True)
    prescription = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+'
    )
    updated_at = models.DateTimeField(auto_now=True)
