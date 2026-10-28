"""Schedule changes: replace weekly windows, manage per-day overrides.

Both are guarded against *orphaning* appointments: a change is refused (and
rolled back) if it would leave an active future appointment outside the
doctor's working hours. Both take the same doctor-profile row lock as booking,
so a schedule edit can never interleave with a booking for that doctor.
"""
from django.db import transaction

from accounts.models import DoctorProfile
from appointments import clock
from appointments.availability import get_booking_policy, weekly_windows
from appointments.exceptions import ScheduleConflict
from appointments.models import ACTIVE_STATUSES, Appointment
from schedules.models import DAY_OFF, DoctorSchedule, ScheduleOverride


def ensure_no_orphaned_appointments(doctor: DoctorProfile) -> None:
    tz = get_booking_policy().clinic_tz
    weekly = weekly_windows(doctor)
    today = clock.now().astimezone(tz).date()
    overrides = {o.date: o for o in doctor.schedule_overrides.filter(date__gte=today)}
    future = Appointment.objects.filter(doctor=doctor, status__in=ACTIVE_STATUSES, start_at__gte=clock.now())

    orphans = []
    for appointment_id, start_at, end_at in future.values_list("id", "start_at", "end_at"):
        local_start, local_end = start_at.astimezone(tz), end_at.astimezone(tz)
        override = overrides.get(local_start.date())
        if override is None:
            windows = weekly.get(local_start.isoweekday(), [])
        elif override.kind == DAY_OFF:
            windows = []
        else:
            windows = [(override.start_time, override.end_time)]
        if not any(start <= local_start.time() and local_end.time() <= end for start, end in windows):
            orphans.append(appointment_id)
    if orphans:
        raise ScheduleConflict(orphans)


def replace_weekly_schedule(doctor: DoctorProfile, *, slot_duration_minutes: int, windows: list[dict]) -> None:
    with transaction.atomic():
        DoctorProfile.objects.select_for_update().get(pk=doctor.pk)
        doctor.weekly_schedules.all().delete()
        DoctorSchedule.objects.bulk_create([DoctorSchedule(doctor=doctor, **window) for window in windows])
        doctor.slot_duration_minutes = slot_duration_minutes
        doctor.save(update_fields=["slot_duration_minutes", "updated_at"])
        ensure_no_orphaned_appointments(doctor)


def add_override(doctor: DoctorProfile, **fields) -> ScheduleOverride:
    with transaction.atomic():
        DoctorProfile.objects.select_for_update().get(pk=doctor.pk)
        override = ScheduleOverride.objects.create(doctor=doctor, **fields)
        ensure_no_orphaned_appointments(doctor)
        return override


def remove_override(doctor: DoctorProfile, override_id: int) -> None:
    ScheduleOverride.objects.filter(pk=override_id, doctor=doctor).delete()
