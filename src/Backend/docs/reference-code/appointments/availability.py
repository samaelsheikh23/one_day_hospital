"""Availability: from a doctor's weekly schedule (plus per-day overrides) to concrete slots.

Instants are timezone-aware (Django stores UTC). Weekly windows and override
times are *clinic-local wall-clock* values, interpreted in the clinic's time
zone (the `clinic.timezone` system setting).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from accounts.models import DoctorProfile
from appointments import clock
from appointments.exceptions import BookingTooFarAhead, BookingTooSoon, SlotNotAvailable
from appointments.models import ACTIVE_STATUSES, Appointment
from core.services import get_settings
from schedules.models import DAY_OFF, ScheduleOverride


@dataclass(frozen=True)
class BookingPolicy:
    clinic_tz: ZoneInfo
    min_lead_hours: int
    max_days_ahead: int
    cancellation_cutoff_hours: int


@dataclass(frozen=True)
class Slot:
    start_at: datetime
    end_at: datetime


def get_booking_policy() -> BookingPolicy:
    values = get_settings()
    return BookingPolicy(
        clinic_tz=ZoneInfo(values["clinic.timezone"]),
        min_lead_hours=int(values["booking.min_lead_hours"]),
        max_days_ahead=int(values["booking.max_days_ahead"]),
        cancellation_cutoff_hours=int(values["booking.cancellation_cutoff_hours"]),
    )


def _to_minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def _day_start(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz)


def weekly_windows(doctor: DoctorProfile) -> dict[int, list[tuple[time, time]]]:
    """{ISO weekday: [(start, end), ...]} of the doctor's active weekly rows."""
    weekly: dict[int, list[tuple[time, time]]] = {}
    rows = doctor.weekly_schedules.filter(is_active=True).order_by("start_time")
    for row in rows:
        weekly.setdefault(row.weekday, []).append((row.start_time, row.end_time))
    return weekly


def _overrides(doctor: DoctorProfile, first_day: date, day_after: date) -> dict[date, ScheduleOverride]:
    overrides = doctor.schedule_overrides.filter(date__gte=first_day, date__lt=day_after)
    return {override.date: override for override in overrides}


def _busy(doctor: DoctorProfile, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    query = Appointment.objects.filter(
        doctor=doctor, status__in=ACTIVE_STATUSES, start_at__lt=end, end_at__gt=start
    )
    return list(query.values_list("start_at", "end_at"))


def _grid(day, duration, tz, weekly, overrides) -> list[Slot]:
    """The doctor's slots on one clinic-local day, before any availability rule is applied."""
    override = overrides.get(day)
    if override is not None and override.kind == DAY_OFF:
        return []
    windows = [(override.start_time, override.end_time)] if override is not None else weekly.get(day.isoweekday(), [])
    slots = []
    for start_time, end_time in windows:
        minute, last = _to_minutes(start_time), _to_minutes(end_time)
        while minute + duration <= last:
            start_at = datetime.combine(day, time(minute // 60, minute % 60), tzinfo=tz)
            slots.append(Slot(start_at=start_at, end_at=start_at + timedelta(minutes=duration)))
            minute += duration
    return slots


def _overlaps(slot: Slot, busy: list[tuple[datetime, datetime]]) -> bool:
    return any(start < slot.end_at and end > slot.start_at for start, end in busy)


def resolve_slot(doctor: DoctorProfile, start_at: datetime) -> Slot:
    """Return the slot starting exactly at `start_at`, or raise.

    The request must hit one of the doctor's grid slots; lead time and booking
    horizon apply. The server derives the end time (slot duration): clients
    never send it.
    """
    if timezone.is_naive(start_at):
        raise SlotNotAvailable()
    policy = get_booking_policy()
    now = clock.now()
    if start_at < now + timedelta(hours=policy.min_lead_hours):
        raise BookingTooSoon(policy.min_lead_hours)
    if start_at > now + timedelta(days=policy.max_days_ahead):
        raise BookingTooFarAhead(policy.max_days_ahead)

    day = start_at.astimezone(policy.clinic_tz).date()
    grid = _grid(day, doctor.slot_duration_minutes, policy.clinic_tz, weekly_windows(doctor), _overrides(doctor, day, day + timedelta(days=1)))
    for slot in grid:
        if slot.start_at == start_at:
            return slot
    raise SlotNotAvailable()


def list_day_slots(doctor: DoctorProfile, day: date) -> list[dict]:
    """Every grid slot of a clinic-local day, each tagged 'available', 'booked' or 'past'."""
    policy = get_booking_policy()
    tz = policy.clinic_tz
    day_start = _day_start(day, tz)
    busy = _busy(doctor, day_start, day_start + timedelta(days=1))
    weekly = weekly_windows(doctor)
    overrides = _overrides(doctor, day, day + timedelta(days=1))
    earliest = clock.now() + timedelta(hours=policy.min_lead_hours)

    slots = []
    for slot in _grid(day, doctor.slot_duration_minutes, tz, weekly, overrides):
        if slot.start_at < earliest:
            state = "past"
        elif _overlaps(slot, busy):
            state = "booked"
        else:
            state = "available"
        slots.append({"start_at": slot.start_at, "end_at": slot.end_at, "status": state})
    return slots


def next_available_at(doctor: DoctorProfile, *, days: int = 14):
    """First bookable slot within `days`, or None (three queries in total)."""
    policy = get_booking_policy()
    tz = policy.clinic_tz
    now = clock.now()
    first_day = now.astimezone(tz).date()
    last_day = first_day + timedelta(days=days)
    weekly = weekly_windows(doctor)
    overrides = _overrides(doctor, first_day, last_day)
    busy = _busy(doctor, _day_start(first_day, tz), _day_start(last_day, tz))
    earliest = now + timedelta(hours=policy.min_lead_hours)
    latest = now + timedelta(days=policy.max_days_ahead)

    for offset in range(days):
        day = first_day + timedelta(days=offset)
        for slot in _grid(day, doctor.slot_duration_minutes, tz, weekly, overrides):
            if earliest <= slot.start_at <= latest and not _overlaps(slot, busy):
                return slot.start_at
    return None
