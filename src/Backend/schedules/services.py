"""Slot generation: weekly windows -> overrides -> blocked/booked/past.

Slots are never stored; they are computed from the doctor's weekly windows, a
possible override for that date, the doctor's slot length, blocked slots and
live appointments. Changing a schedule therefore never touches existing
appointments.
"""

import datetime as dt

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from appointments.models import Appointment
from core.exceptions import SlotUnavailable

from .models import BlockedSlot, DoctorSchedule, ScheduleOverride

OPENING_TIME = dt.time(9)
CLOSING_TIME = dt.time(22)
WORKING_WEEKDAYS = (5, 6, 0, 1, 2, 3)  # Saturday to Thursday


def create_default_schedule(doctor):
    DoctorSchedule.objects.bulk_create(
        [
            DoctorSchedule(doctor=doctor, weekday=day, start_time=OPENING_TIME, end_time=CLOSING_TIME)
            for day in WORKING_WEEKDAYS
        ]
    )


def _aware(date, time):
    return timezone.make_aware(dt.datetime.combine(date, time))


def windows_for_date(doctor, date):
    """[(start_dt, end_dt)] the doctor works on a local date (aware datetimes)."""
    override = ScheduleOverride.objects.filter(doctor=doctor, date=date).first()
    if override is not None:
        if override.kind == ScheduleOverride.Kind.DAY_OFF:
            return []
        windows = [override]
    else:
        windows = DoctorSchedule.objects.filter(
            doctor=doctor, weekday=date.weekday(), is_active=True
        ).order_by('start_time')
    # Also bound any legacy or admin-entered hours outside clinic hours.
    return [
        (_aware(date, max(w.start_time, OPENING_TIME)), _aware(date, min(w.end_time, CLOSING_TIME)))
        for w in windows
        if w.start_time < CLOSING_TIME and w.end_time > OPENING_TIME
    ]


def generate_slots(doctor, date, *, exclude_appointment_id=None):
    duration = dt.timedelta(minutes=doctor.slot_duration_minutes)
    windows = windows_for_date(doctor, date)
    if not windows:
        return []

    day_start = min(w[0] for w in windows)
    day_end = max(w[1] for w in windows)
    live = Appointment.objects.filter(
        doctor=doctor,
        status__in=Appointment.ACTIVE_STATUSES,
        start_at__lt=day_end,
        end_at__gt=day_start,
    )
    if exclude_appointment_id:
        live = live.exclude(pk=exclude_appointment_id)
    booked = list(live.values_list('start_at', 'end_at', 'pk'))
    blocked = set(
        BlockedSlot.objects.filter(doctor=doctor, start_at__gte=day_start, start_at__lt=day_end).values_list(
            'start_at', flat=True
        )
    )
    now = timezone.now()

    slots = []
    for window_start, window_end in windows:
        cursor = window_start
        while cursor + duration <= window_end:
            end = cursor + duration
            hit = next((b for b in booked if b[0] < end and b[1] > cursor), None)
            if hit:
                state, appointment_id = 'booked', hit[2]
            elif cursor in blocked:
                state, appointment_id = 'blocked', None
            elif cursor <= now:
                state, appointment_id = 'past', None
            else:
                state, appointment_id = 'available', None
            slots.append(
                {
                    'start_at': cursor,
                    'end_at': end,
                    'status': state,
                    'appointment_id': appointment_id,
                }
            )
            cursor = end
    return slots


def check_slot_bookable(doctor, start_at, *, exclude_appointment_id=None):
    """Return the matching slot, or raise 400 (not a real slot) / 409 (taken)."""
    local_date = timezone.localtime(start_at).date()
    slots = generate_slots(doctor, local_date, exclude_appointment_id=exclude_appointment_id)
    slot = next((s for s in slots if s['start_at'] == start_at), None)
    if slot is None:
        raise ValidationError({'start_at': "This time is not one of the doctor's available slots."})
    if slot['status'] == 'past':
        raise ValidationError({'start_at': 'This time has already passed.'})
    if slot['status'] in ('booked', 'blocked'):
        raise SlotUnavailable()
    return slot


def live_appointments_outside_schedule(doctor):
    """Future live appointments that no longer sit inside the doctor's hours."""
    now = timezone.now()
    outside = []
    for appt in Appointment.objects.filter(
        doctor=doctor, status__in=Appointment.ACTIVE_STATUSES, start_at__gte=now
    ).select_related('patient__user'):
        local_date = timezone.localtime(appt.start_at).date()
        if not any(s <= appt.start_at and appt.end_at <= e for s, e in windows_for_date(doctor, local_date)):
            outside.append(appt)
    return outside
