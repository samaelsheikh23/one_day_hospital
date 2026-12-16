from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from core.localization import arabic_display_name


class User(AbstractUser):

    class Role(models.TextChoices):
        PATIENT = 'patient', 'Patient'
        DOCTOR = 'doctor', 'Doctor'
        RECEPTIONIST = 'receptionist', 'Receptionist'
        ADMIN = 'admin', 'Admin'

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        INACTIVE = 'inactive', 'Inactive'      # sign-in blocked
        SUSPENDED = 'suspended', 'Suspended'   # access temporarily restricted

    email = models.EmailField(unique=True, null=True, blank=True)

    phone_number = models.CharField(max_length=20, blank=True, null=True)

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.PATIENT
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    national_id = models.CharField(max_length=14, blank=True)
    # Staff-only details shown on the user profile screens.
    job_title = models.CharField(max_length=100, blank=True)
    department = models.CharField(max_length=100, blank=True)
    work_location = models.CharField(max_length=150, blank=True)

    # Soft delete: history (appointments, payments) must survive for audit.
    deleted_at = models.DateTimeField(null=True, blank=True)
    # Development/demo field storing plain password alongside Django's hashed `password`.
    plain_password = models.CharField(max_length=128, blank=True, default='')
    # Persistent user avatar data URL and UI/notification preferences.
    profile_photo = models.TextField(blank=True, default='')
    preferences = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower('email'),
                condition=Q(deleted_at__isnull=True),
                name='accounts_user_unique_active_email_lower',
            ),
            models.UniqueConstraint(
                fields=['phone_number'],
                condition=Q(deleted_at__isnull=True) & Q(phone_number__isnull=False) & ~Q(phone_number=''),
                name='accounts_user_unique_active_phone',
            ),
            models.UniqueConstraint(
                fields=['national_id'],
                condition=Q(deleted_at__isnull=True) & ~Q(national_id=''),
                name='accounts_user_unique_active_national_id',
            ),
        ]

    def set_password(self, raw_password):
        super().set_password(raw_password)
        self.plain_password = raw_password if settings.LOCAL_DEMO_PASSWORDS and raw_password else ''

    def set_unusable_password(self):
        super().set_unusable_password()
        self.plain_password = ''

    def save(self, *args, **kwargs):
        # Only an active account may sign in.
        self.is_active = self.status == self.Status.ACTIVE and self.deleted_at is None
        super().save(*args, **kwargs)

    @property
    def display_id(self):
        prefix = {
            self.Role.DOCTOR: 'DOC-',
            self.Role.RECEPTIONIST: 'REC-',
            self.Role.ADMIN: 'ADM-',
        }.get(self.role)
        return f'{prefix}{self.pk:04d}' if prefix else f'{self.pk:06d}'

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def full_name_ar(self):
        return arabic_display_name(self.get_full_name())

    def __str__(self):
        return f"{self.username} - {self.role}"


class PatientProfile(models.Model):
    user = models.OneToOneField(
        User, primary_key=True, on_delete=models.CASCADE, related_name='patient_profile'
    )
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, blank=True)
    address = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    allergies = models.TextField(blank=True)
    chronic_conditions = models.TextField(blank=True)
    current_medications = models.TextField(blank=True)
    medical_history = models.TextField(blank=True)
    insurance_provider = models.CharField(max_length=100, blank=True)
    insurance_policy_number = models.CharField(max_length=50, blank=True)
    # Added for the patient-profile screens.
    blood_type = models.CharField(max_length=7, blank=True)
    governorate = models.CharField(max_length=40, blank=True)

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = timezone.localdate()
        dob = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    def __str__(self):
        return f'Patient {self.user_id}'


class DoctorProfile(models.Model):

    class Approval(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    user = models.OneToOneField(
        User, primary_key=True, on_delete=models.CASCADE, related_name='doctor_profile'
    )
    specialty = models.ForeignKey(
        'specialties.Specialty', on_delete=models.PROTECT, related_name='doctors'
    )
    license_number = models.CharField(max_length=50, blank=True)
    bio = models.TextField(blank=True)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2)
    slot_duration_minutes = models.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(5)]
    )
    approval_status = models.CharField(
        max_length=10, choices=Approval.choices, default=Approval.PENDING
    )
    is_accepting_appointments = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Added for the doctor profile / directory screens.
    clinic = models.CharField(max_length=60, blank=True)
    years_of_experience = models.PositiveSmallIntegerField(default=0)
    qualifications = models.TextField(blank=True)
    languages = models.CharField(max_length=100, blank=True)
    clinical_interests = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(consultation_fee__gte=0),
                name='accounts_doctor_fee_non_negative',
            ),
        ]

    def __str__(self):
        return f'Doctor {self.user_id}'


class PasswordResetCode(models.Model):
    """6-digit emailed code used by the forgot-password flow and invitations."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reset_codes')
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    used_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        indexes = [models.Index(fields=['user', '-created_at'])]


class PhoneLoginOTP(models.Model):
    """6-digit OTP code sent for phone-number passwordless sign-in."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='phone_otps')
    phone_number = models.CharField(max_length=20)
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        indexes = [models.Index(fields=['user', '-created_at'])]


class EmailLoginOTP(models.Model):
    """Login codes are independent of password reset and SMS verification."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_otps')
    email = models.EmailField()
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        indexes = [models.Index(fields=['user', '-created_at'])]


class SocialAccount(models.Model):
    """Links an external OAuth provider identity (Google / Apple) to a User."""

    class Provider(models.TextChoices):
        GOOGLE = 'google', 'Google'
        APPLE = 'apple', 'Apple'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='social_accounts')
    provider = models.CharField(max_length=20, choices=Provider.choices)
    provider_user_id = models.CharField(max_length=255)
    email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['provider', 'provider_user_id'],
                name='accounts_social_unique_provider_uid',
            ),
            models.UniqueConstraint(
                fields=['user', 'provider'],
                name='accounts_social_unique_user_provider',
            ),
        ]

    def __str__(self):
        return f'{self.provider}:{self.user_id}'
