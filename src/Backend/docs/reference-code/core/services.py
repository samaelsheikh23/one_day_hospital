"""System settings: defaults and validation rules, in one place."""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from core.models import SystemSetting

SETTING_DEFAULTS = {
    "clinic.name": "Smile Clinic",
    "clinic.timezone": "UTC",
    "booking.min_lead_hours": 2,
    "booking.max_days_ahead": 30,
    "booking.cancellation_cutoff_hours": 12,
}


class SettingError(ValueError):
    """Raised with a human-readable reason when an admin submits an invalid value."""


def _require(condition, message):
    if not condition:
        raise SettingError(message)


def _non_empty_text(value):
    _require(isinstance(value, str) and 0 < len(value.strip()) <= 100, "Must be text of 1-100 characters.")
    return value.strip()


def _timezone(value):
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, TypeError, ValueError):
        raise SettingError("Must be a valid IANA time zone, e.g. 'Africa/Cairo'.") from None
    return value


def _integer(minimum=0):
    def rule(value):
        _require(isinstance(value, int) and not isinstance(value, bool) and value >= minimum, f"Must be an integer >= {minimum}.")
        return value

    return rule


# key -> (description shown in the admin UI, validation rule)
SETTING_RULES = {
    "clinic.name": ("Display name of the clinic.", _non_empty_text),
    "clinic.timezone": ("IANA time zone in which all schedules are interpreted.", _timezone),
    "booking.min_lead_hours": ("Minimum notice, in hours, before a slot can be booked.", _integer()),
    "booking.max_days_ahead": ("How many days ahead patients may book.", _integer(minimum=1)),
    "booking.cancellation_cutoff_hours": (
        "Patients may cancel or reschedule only until this many hours before the start.",
        _integer(),
    ),
}


def get_settings() -> dict:
    """Every setting: the stored value, or the default when no row exists."""
    stored = dict(SystemSetting.objects.values_list("key", "value"))
    return {key: stored.get(key, default) for key, default in SETTING_DEFAULTS.items()}
