"""Business-rule errors of the booking domain.

Each carries a stable machine-readable ``code`` and an HTTP status; the single
handler in core.exceptions renders them as {"code": ..., "detail": ...}.
"""
from core.exceptions import Conflict, Forbidden, NotFound, Unprocessable

__all__ = [
    "BookingTooFarAhead",
    "BookingTooSoon",
    "CancellationCutoffPassed",
    "Conflict",
    "DoctorNotBookable",
    "Forbidden",
    "InvalidStatusTransition",
    "NotFound",
    "PatientRequired",
    "ProfileIncomplete",
    "ScheduleConflict",
    "SlotAlreadyBooked",
    "SlotNotAvailable",
    "Unprocessable",
]


class DoctorNotBookable(Unprocessable):
    code = "DOCTOR_NOT_BOOKABLE"
    default_message = "This doctor is not open for booking."


class PatientRequired(Unprocessable):
    code = "PATIENT_REQUIRED"
    default_message = "Staff must book on behalf of a specific patient."


class ProfileIncomplete(Forbidden):
    code = "PROFILE_INCOMPLETE"
    default_message = "Complete your profile before booking an appointment."


class BookingTooSoon(Unprocessable):
    code = "BOOKING_TOO_SOON"
    default_message = "Appointments must be booked at least {min_lead_hours} hours in advance."

    def __init__(self, min_lead_hours):
        super().__init__(self.default_message.format(min_lead_hours=min_lead_hours), min_lead_hours=min_lead_hours)


class BookingTooFarAhead(Unprocessable):
    code = "BOOKING_TOO_FAR_AHEAD"
    default_message = "Appointments can be booked at most {max_days_ahead} days in advance."

    def __init__(self, max_days_ahead):
        super().__init__(self.default_message.format(max_days_ahead=max_days_ahead), max_days_ahead=max_days_ahead)


class SlotNotAvailable(Unprocessable):
    code = "SLOT_NOT_AVAILABLE"
    default_message = "The selected time is not one of this doctor's bookable slots."


class SlotAlreadyBooked(Conflict):
    code = "SLOT_ALREADY_BOOKED"
    default_message = "This slot was just booked by another patient. Please choose another time."


class InvalidStatusTransition(Conflict):
    code = "INVALID_STATUS_TRANSITION"
    default_message = "This action is not allowed for an appointment in its current state."

    def __init__(self, from_status="", to_status="", message=None):
        super().__init__(message or self.default_message, current_status=from_status, requested_status=to_status)


class CancellationCutoffPassed(Conflict):
    code = "CANCELLATION_CUTOFF_PASSED"
    default_message = "Appointments can no longer be changed less than {cancellation_cutoff_hours} hours before they start."

    def __init__(self, cancellation_cutoff_hours):
        super().__init__(
            self.default_message.format(cancellation_cutoff_hours=cancellation_cutoff_hours),
            cancellation_cutoff_hours=cancellation_cutoff_hours,
        )


class ScheduleConflict(Conflict):
    code = "SCHEDULE_CONFLICTS_WITH_BOOKINGS"
    default_message = "This change would leave existing appointments outside the doctor's working hours."

    def __init__(self, appointment_ids):
        super().__init__(self.default_message, appointment_ids=appointment_ids)
