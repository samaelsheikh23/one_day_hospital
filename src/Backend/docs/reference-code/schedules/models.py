from django.db import models
from django.db.models import F, Q

# Values referenced from inside `class Meta`, where nested TextChoices are not in scope.
DAY_OFF = "day_off"
CUSTOM_HOURS = "custom_hours"


class DoctorSchedule(models.Model):
    """Recurring weekly working window, in clinic-local wall-clock time.

    Several rows per weekday are allowed (e.g. 09:00-12:00 and 13:00-17:00).
    """

    class Weekday(models.IntegerChoices):
        MONDAY = 1, "Monday"
        TUESDAY = 2, "Tuesday"
        WEDNESDAY = 3, "Wednesday"
        THURSDAY = 4, "Thursday"
        FRIDAY = 5, "Friday"
        SATURDAY = 6, "Saturday"
        SUNDAY = 7, "Sunday"

    doctor = models.ForeignKey(
        "accounts.DoctorProfile", on_delete=models.CASCADE, related_name="weekly_schedules"
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("weekday", "start_time")
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "weekday", "start_time", "end_time"], name="schedules_window_unique"
            ),
            models.CheckConstraint(condition=Q(end_time__gt=F("start_time")), name="schedules_window_end_after_start"),
        ]

    def __str__(self):
        return f"{self.doctor_id} {self.get_weekday_display()} {self.start_time}-{self.end_time}"


class ScheduleOverride(models.Model):
    """Per-day exception for a doctor: a day off, or custom hours replacing the weekly row."""

    class Kind(models.TextChoices):
        DAY_OFF = DAY_OFF, "Day off"
        CUSTOM_HOURS = CUSTOM_HOURS, "Custom hours"

    doctor = models.ForeignKey(
        "accounts.DoctorProfile", on_delete=models.CASCADE, related_name="schedule_overrides"
    )
    date = models.DateField()
    kind = models.CharField(max_length=15, choices=Kind.choices)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ("date",)
        constraints = [
            models.UniqueConstraint(fields=["doctor", "date"], name="schedules_override_one_per_day"),
            models.CheckConstraint(
                condition=(
                    Q(kind=DAY_OFF)
                    | (
                        Q(kind=CUSTOM_HOURS, start_time__isnull=False, end_time__isnull=False)
                        & Q(end_time__gt=F("start_time"))
                    )
                ),
                name="schedules_override_hours_consistent",
            ),
        ]

    def __str__(self):
        return f"{self.doctor_id} {self.date} {self.kind}"
