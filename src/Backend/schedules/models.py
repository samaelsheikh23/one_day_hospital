from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Weekday(models.IntegerChoices):
    """Same numbering as Python's date.weekday(): Monday = 0 ... Sunday = 6."""
    MONDAY = 0, 'Monday'
    TUESDAY = 1, 'Tuesday'
    WEDNESDAY = 2, 'Wednesday'
    THURSDAY = 3, 'Thursday'
    FRIDAY = 4, 'Friday'
    SATURDAY = 5, 'Saturday'
    SUNDAY = 6, 'Sunday'


class DoctorSchedule(models.Model):
    """One recurring weekly working window (a doctor can have several per day)."""

    doctor = models.ForeignKey(
        'accounts.DoctorProfile', on_delete=models.CASCADE, related_name='schedules'
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['weekday', 'start_time']
        constraints = [
            models.UniqueConstraint(
                fields=['doctor', 'weekday', 'start_time', 'end_time'],
                name='schedules_window_unique',
            ),
            models.CheckConstraint(
                condition=Q(end_time__gt=F('start_time')),
                name='schedules_window_end_after_start',
            ),
        ]


class ScheduleOverride(models.Model):
    """A single date that replaces the weekly pattern: a day off or custom hours."""

    class Kind(models.TextChoices):
        DAY_OFF = 'day_off', 'Day off'
        CUSTOM_HOURS = 'custom_hours', 'Custom hours'

    doctor = models.ForeignKey(
        'accounts.DoctorProfile', on_delete=models.CASCADE, related_name='overrides'
    )
    date = models.DateField()
    kind = models.CharField(max_length=15, choices=Kind.choices)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['date']
        constraints = [
            models.UniqueConstraint(
                fields=['doctor', 'date'], name='schedules_override_one_per_day'
            ),
            models.CheckConstraint(
                condition=Q(kind='day_off') | (
                    Q(kind='custom_hours')
                    & Q(start_time__isnull=False)
                    & Q(end_time__isnull=False)
                    & Q(end_time__gt=F('start_time'))
                ),
                name='schedules_override_hours_consistent',
            ),
        ]


class BlockedSlot(models.Model):
    """A single bookable slot that staff closed (and can reopen)."""

    doctor = models.ForeignKey(
        'accounts.DoctorProfile', on_delete=models.CASCADE, related_name='blocked_slots'
    )
    start_at = models.DateTimeField()
    reason = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start_at']
        constraints = [
            models.UniqueConstraint(
                fields=['doctor', 'start_at'], name='schedules_blocked_slot_unique'
            ),
        ]
