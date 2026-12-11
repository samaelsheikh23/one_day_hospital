"""Profile-completion rules: what "profile completed" means for each role."""
from accounts.models import PatientProfile, User

PATIENT_REQUIRED_FIELDS = ("date_of_birth", "gender", "address", "emergency_contact_name", "emergency_contact_phone")
DOCTOR_REQUIRED_FIELDS = ("license_number", "bio")  # plus a specialty (always set) and >= 1 weekly working window


def profile_is_complete(user: User) -> bool:
    """Receptionists and admins need nothing beyond their account."""
    if user.role == User.Role.PATIENT:
        profile = getattr(user, "patient_profile", None)
        return profile is not None and all(getattr(profile, field) for field in PATIENT_REQUIRED_FIELDS)
    if user.role == User.Role.DOCTOR:
        profile = getattr(user, "doctor_profile", None)
        return (
            profile is not None
            and all(getattr(profile, field) for field in DOCTOR_REQUIRED_FIELDS)
            and profile.weekly_schedules.filter(is_active=True).exists()
        )
    return True
