from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.utils import timezone


class User(AbstractUser):
    # Same fields as the model that already exists in the real project.
    class Role(models.TextChoices):
        PATIENT = "patient", "Patient"
        DOCTOR = "doctor", "Doctor"
        RECEPTIONIST = "receptionist", "Receptionist"
        ADMIN = "admin", "Admin"

    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PATIENT)

    @property
    def display_name(self):
        return self.get_full_name() or self.username


class PatientProfile(models.Model):
    class Gender(models.TextChoices):
        FEMALE = "female", "Female"
        MALE = "male", "Male"
        OTHER = "other", "Other"

    # primary_key=True => profile id == user id; CASCADE: deleting the user removes the profile.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, primary_key=True, on_delete=models.CASCADE, related_name="patient_profile"
    )
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=Gender.choices, blank=True)
    address = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    # Medical information (sensitive): only the patient, the assigned doctor,
    # receptionists and admins may read it.
    allergies = models.TextField(blank=True)
    chronic_conditions = models.TextField(blank=True)
    current_medications = models.TextField(blank=True)
    medical_history = models.TextField(blank=True)
    insurance_provider = models.CharField(max_length=100, blank=True)
    insurance_policy_number = models.CharField(max_length=50, blank=True)

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = timezone.localdate()
        return today.year - self.date_of_birth.year - ((today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day))

    def __str__(self):
        return f"PatientProfile(user_id={self.user_id})"


class DoctorProfile(models.Model):
    class ApprovalStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    class SlotDuration(models.IntegerChoices):
        MIN_10 = 10, "10 minutes"
        MIN_15 = 15, "15 minutes"
        MIN_20 = 20, "20 minutes"
        MIN_30 = 30, "30 minutes"
        MIN_45 = 45, "45 minutes"
        MIN_60 = 60, "60 minutes"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, primary_key=True, on_delete=models.CASCADE, related_name="doctor_profile"
    )
    specialty = models.ForeignKey("specialties.Specialty", on_delete=models.PROTECT, related_name="doctors")
    license_number = models.CharField(max_length=50, blank=True)
    bio = models.TextField(blank=True)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    slot_duration_minutes = models.PositiveSmallIntegerField(
        choices=SlotDuration.choices, default=SlotDuration.MIN_30
    )
    # A self-registered doctor stays PENDING (hidden from patients, not bookable) until an admin approves.
    approval_status = models.CharField(
        max_length=10, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING
    )
    is_accepting_appointments = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(consultation_fee__gte=0), name="accounts_doctor_fee_non_negative"),
        ]

    def __str__(self):
        return f"DoctorProfile(user_id={self.user_id})"
