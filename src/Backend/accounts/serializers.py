import datetime as dt
import re

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.services import get_setting

from . import services
from .models import DoctorProfile, PatientProfile, User

GENDERS = ['male', 'female', 'other']
BLOOD_TYPES = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'Unknown']
MEDICAL_FIELDS = (
    'blood_type',
    'allergies',
    'chronic_conditions',
    'current_medications',
    'medical_history',
)


def validate_national_id_value(value, *, instance=None, required=False):
    cleaned = services.to_ascii_digits((value or '').strip())
    if not cleaned:
        if required and getattr(settings, 'STRICT_AUTH_CONSTRAINTS', True):
            raise serializers.ValidationError('National ID must be exactly 14 digits.')
        return ''
    if not re.fullmatch(r'[0-9]{14}', cleaned):
        raise serializers.ValidationError('National ID must be exactly 14 digits.')
    qs = User.objects.filter(deleted_at__isnull=True, national_id=cleaned)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError('A user with this National ID already exists.')
    return cleaned


def validate_phone_unique(value, instance=None):
    if not value:
        return '' if value == '' else value
    try:
        normalized = services.validate_strict_egyptian_phone(value, required=False)
    except serializers.ValidationError as exc:
        detail = exc.detail
        if isinstance(detail, dict) and 'phone_number' in detail:
            raise serializers.ValidationError(detail['phone_number'])
        raise
    qs = (
        User.objects.filter(deleted_at__isnull=True)
        .exclude(phone_number__isnull=True)
        .exclude(phone_number='')
    )
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    for existing in qs.only('id', 'phone_number'):
        if services.normalize_phone(existing.phone_number) == normalized:
            raise serializers.ValidationError('A user with this phone number already exists.')
    return normalized


def validate_email_unique(value, instance=None):
    try:
        cleaned = services.normalize_email(value)
    except serializers.ValidationError as exc:
        detail = exc.detail
        if isinstance(detail, dict) and 'email' in detail:
            raise serializers.ValidationError(detail['email'])
        raise
    qs = User.objects.filter(email__iexact=cleaned)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError('A user with this email already exists.')
    return cleaned


# --------------------------------------------------------------------------
# auth
# --------------------------------------------------------------------------


def require_patient_identifier(attrs, user=None):
    if not any(attrs.get(key, getattr(user, key, None)) for key in ('email', 'phone_number', 'national_id')):
        raise serializers.ValidationError({'detail': 'Enter an email, national ID or phone number.'})


class PatientRegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=False, allow_blank=True, max_length=254)
    password = serializers.CharField(trim_whitespace=False, write_only=True)
    full_name = serializers.CharField(required=False, allow_blank=True, max_length=300)
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=20)
    national_id = serializers.CharField(required=False, allow_blank=True, max_length=14)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'phone_number', 'national_id', 'full_name', 'role']
        read_only_fields = ['id', 'role']
        extra_kwargs = {'username': {'required': False}}

    def validate_email(self, value):
        return validate_email_unique(value) if value else None

    def validate_phone_number(self, value):
        return validate_phone_unique(value)

    def validate_national_id(self, value):
        return validate_national_id_value(value)

    def validate_full_name(self, value):
        if value or getattr(settings, 'STRICT_AUTH_CONSTRAINTS', True):
            return services.validate_full_name(value)
        return value

    def validate_password(self, value):
        if not value:
            return ''
        return services.validate_password_strength(value)

    def validate(self, attrs):
        require_patient_identifier(attrs)
        if settings.STRICT_AUTH_CONSTRAINTS and not attrs.get('full_name'):
            raise serializers.ValidationError({'full_name': 'Enter a valid full name (at least 2 letters).'})
        return attrs

    def create(self, validated_data):
        validated_data.setdefault('email', None)
        try:
            return services.create_user(role=User.Role.PATIENT, **validated_data)
        except IntegrityError as exc:
            if getattr(exc.__cause__, 'sqlstate', None) != '23505':
                raise
            raise serializers.ValidationError(
                {'detail': 'An account with these details already exists.'}
            ) from exc

    def to_representation(self, instance):
        return {
            'id': instance.id,
            'username': instance.username,
            'email': instance.email,
            'full_name': instance.display_name,
            'phone_number': instance.phone_number,
            'national_id': instance.national_id,
            'role': instance.role,
        }


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Authenticate a password with one account identifier and an optional portal."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'] = serializers.EmailField(required=False, write_only=True)
        self.fields['national_id'] = serializers.CharField(required=False, write_only=True, max_length=14)
        self.fields['phone_number'] = serializers.CharField(required=False, write_only=True, max_length=20)
        self.fields['portal'] = serializers.ChoiceField(
            choices=User.Role.choices, required=False, write_only=True
        )
        self.fields[self.username_field].required = False

    def validate(self, attrs):
        identifiers = [
            key for key in ('email', 'national_id', 'phone_number', self.username_field) if attrs.get(key)
        ]
        if len(identifiers) != 1:
            raise serializers.ValidationError({'detail': 'Enter an email, national ID or phone number.'})
        key = identifiers[0]
        value = attrs[key]
        users = User.objects.filter(deleted_at__isnull=True)
        if key == 'email':
            user = users.filter(email__iexact=services.normalize_email(value)).first()
        elif key in ('national_id', 'phone_number'):
            if key == 'phone_number':
                value = services.validate_strict_egyptian_phone(value, required=True)
            else:
                value = services.to_ascii_digits(value)
                if not re.fullmatch(r'[0-9]{14}', value):
                    raise serializers.ValidationError(
                        {'national_id': 'National ID must be exactly 14 digits.'}
                    )
            user = users.filter(role=User.Role.PATIENT, **{key: value}).first()
            if not user:
                raise AuthenticationFailed('Invalid sign-in details.', 'no_active_account')
        else:
            user = users.filter(username=value).first()
        if user:
            attrs[self.username_field] = user.username

        portal = attrs.get('portal')
        if user is None or user.deleted_at is not None:
            raise AuthenticationFailed('Invalid email or password.', 'no_active_account')
        if portal and user.role != portal:
            # Same message as a wrong email/portal so roles can't be probed.
            raise AuthenticationFailed('Invalid email or password.', 'no_active_account')
        if user.status != User.Status.ACTIVE:
            raise AuthenticationFailed(
                'This account is inactive or suspended. Contact administration.',
                'no_active_account',
            )
        if not services.verify_and_sync_user_password(user, attrs.get('password', '')):
            if key in ('national_id', 'phone_number'):
                raise AuthenticationFailed('Invalid sign-in details.', 'no_active_account')
            raise AuthenticationFailed('Incorrect password. Please try again.', 'no_active_account')

        data = super().validate(attrs)
        data['user'] = MeSerializer(self.user).data
        return data


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        trim_whitespace=False, write_only=True, required=False, allow_blank=True
    )
    new_password = serializers.CharField(trim_whitespace=False, write_only=True)
    confirm_password = serializers.CharField(trim_whitespace=False, write_only=True, required=False)

    def validate(self, attrs):
        user = self.context['request'].user
        services.sync_user_password(user)
        has_pw = user.has_usable_password()
        if has_pw and (
            not attrs.get('current_password')
            or not services.verify_and_sync_user_password(user, attrs['current_password'])
        ):
            raise serializers.ValidationError({'current_password': 'Current password is incorrect.'})
        if attrs.get('confirm_password') not in (None, attrs['new_password']):
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        services.validate_password_strength(attrs['new_password'])
        if has_pw and user.check_password(attrs['new_password']):
            raise serializers.ValidationError(
                {'new_password': 'Your new password must be different from the current one.'}
            )
        return attrs


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return services.normalize_email(value)


class VerifyCodeSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r'^\d{6}$', error_messages={'invalid': 'Enter the 6-digit code.'})

    def validate_email(self, value):
        return services.normalize_email(value)


class ResetPasswordSerializer(VerifyCodeSerializer):
    new_password = serializers.CharField(trim_whitespace=False, write_only=True)
    confirm_password = serializers.CharField(trim_whitespace=False, write_only=True, required=False)

    def validate(self, attrs):
        if attrs.get('confirm_password') not in (None, attrs['new_password']):
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        services.validate_password_strength(attrs['new_password'], field='new_password')
        return attrs


class PhoneOTPRequestSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=25)
    portal = serializers.ChoiceField(choices=User.Role.choices, required=False, allow_blank=True)

    def validate_phone_number(self, value):
        return services.validate_strict_egyptian_phone(value, required=True)


class PhoneOTPVerifySerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=25)
    code = serializers.CharField(max_length=12)
    portal = serializers.ChoiceField(choices=User.Role.choices, required=False, allow_blank=True)

    def validate_phone_number(self, value):
        return services.validate_strict_egyptian_phone(value, required=True)

    def validate_code(self, value):
        cleaned = services.to_ascii_digits((value or '').strip())
        if not re.fullmatch(r'[0-9]{6}', cleaned):
            raise serializers.ValidationError('Enter the 6-digit OTP code.')
        return cleaned


class EmailOTPRequestSerializer(EmailSerializer):
    portal = serializers.ChoiceField(choices=User.Role.choices, required=False, allow_blank=True)


class EmailOTPVerifySerializer(EmailOTPRequestSerializer):
    code = serializers.RegexField(r'^\d{6}$', error_messages={'invalid': 'Enter the 6-digit code.'})


class GoogleOAuthSerializer(serializers.Serializer):
    id_token = serializers.CharField(required=False, allow_blank=True)
    access_token = serializers.CharField(required=False, allow_blank=True)
    code = serializers.CharField(required=False, allow_blank=True)
    redirect_uri = serializers.CharField(required=False, allow_blank=True)
    portal = serializers.ChoiceField(choices=User.Role.choices, required=False, allow_blank=True)

    def validate(self, attrs):
        if not any((attrs.get('id_token'), attrs.get('access_token'), attrs.get('code'))):
            raise serializers.ValidationError('Provide id_token, access_token, or code from Google.')
        return attrs


class AppleOAuthSerializer(serializers.Serializer):
    id_token = serializers.CharField(required=True)
    full_name = serializers.CharField(required=False, allow_blank=True, max_length=300)
    portal = serializers.ChoiceField(choices=User.Role.choices, required=False, allow_blank=True)


# --------------------------------------------------------------------------
# profiles
# --------------------------------------------------------------------------


class PatientProfileSerializer(serializers.ModelSerializer):
    age = serializers.IntegerField(read_only=True)
    gender = serializers.ChoiceField(choices=GENDERS, required=False, allow_blank=True)
    blood_type = serializers.ChoiceField(choices=BLOOD_TYPES, required=False, allow_blank=True)

    class Meta:
        model = PatientProfile
        exclude = ['user']

    def validate_date_of_birth(self, value):
        if value and value > timezone.localdate():
            raise serializers.ValidationError('Date of birth cannot be in the future.')
        return value

    def validate_emergency_contact_phone(self, value):
        if not value:
            return ''
        try:
            return services.validate_strict_egyptian_phone(value, required=False)
        except serializers.ValidationError as exc:
            detail = exc.detail
            if isinstance(detail, dict) and 'phone_number' in detail:
                raise serializers.ValidationError(detail['phone_number'])
            raise

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get('include_medical', True):
            for field in MEDICAL_FIELDS:
                data.pop(field, None)
        return data

    def validate(self, attrs):
        if not self.context.get('can_edit_medical', True):
            blocked = [f for f in MEDICAL_FIELDS if f in attrs]
            if blocked:
                raise serializers.ValidationError(
                    {
                        f: 'Only the patient or an administrator can change medical information.'
                        for f in blocked
                    }
                )
        return attrs


class MeSerializer(serializers.ModelSerializer):
    """The signed-in user, with the profile that matches their role."""

    full_name = serializers.CharField(source='display_name', read_only=True)
    has_password = serializers.SerializerMethodField()
    patient_profile = serializers.SerializerMethodField()
    doctor_profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'display_id',
            'username',
            'email',
            'phone_number',
            'role',
            'status',
            'first_name',
            'last_name',
            'full_name',
            'full_name_ar',
            'national_id',
            'job_title',
            'department',
            'work_location',
            'date_joined',
            'last_login',
            'has_password',
            'profile_photo',
            'preferences',
            'patient_profile',
            'doctor_profile',
        ]

    def get_has_password(self, user):
        return user.has_usable_password() or (settings.LOCAL_DEMO_PASSWORDS and bool(user.plain_password))

    def get_patient_profile(self, user):
        if user.role != User.Role.PATIENT or not hasattr(user, 'patient_profile'):
            return None
        return PatientProfileSerializer(user.patient_profile).data

    def get_doctor_profile(self, user):
        if user.role != User.Role.DOCTOR or not hasattr(user, 'doctor_profile'):
            return None
        from .doctor_serializers import DoctorSerializer

        return DoctorSerializer(user.doctor_profile, context={'include_private': True}).data


class MeUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(required=False, max_length=300)
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=20)
    national_id = serializers.CharField(required=False, allow_blank=True, max_length=14)
    email = serializers.EmailField(required=False)
    current_password = serializers.CharField(required=False, trim_whitespace=False, write_only=True)
    job_title = serializers.CharField(required=False, allow_blank=True, max_length=100)
    department = serializers.CharField(required=False, allow_blank=True, max_length=100)
    work_location = serializers.CharField(required=False, allow_blank=True, max_length=150)
    profile_photo = serializers.RegexField(
        r'\Adata:image/(?:jpeg|png|webp);base64,[A-Za-z0-9+/]+={0,2}\Z',
        required=False,
        allow_blank=True,
        max_length=350000,
        error_messages={'invalid': 'Please choose a valid image file.'},
    )
    doctor_profile = serializers.DictField(required=False)
    preferences = serializers.DictField(required=False)
    patient_profile = serializers.DictField(required=False)

    def validate_full_name(self, value):
        return services.validate_full_name(value)

    def validate_email(self, value):
        user = self.context['request'].user
        cleaned = (value or '').strip().lower()
        if cleaned == (user.email or '').lower():
            return cleaned
        return services.normalize_email(value)

    def validate_national_id(self, value):
        user = self.context['request'].user
        must_keep = user.role == User.Role.PATIENT and bool(user.national_id)
        return validate_national_id_value(value, instance=user, required=must_keep)

    def validate_phone_number(self, value):
        return validate_phone_unique(value, self.context['request'].user)

    def validate(self, attrs):
        user = self.context['request'].user
        email = attrs.get('email')
        if user.role == User.Role.PATIENT:
            require_patient_identifier(attrs, user)
        if email and email.lower() != (user.email or '').lower():
            validate_email_unique(email, user)
            services.sync_user_password(user)
            if not user.has_usable_password():
                raise serializers.ValidationError(
                    {'current_password': 'Set a password in Settings before changing your email address.'}
                )
            if not services.verify_and_sync_user_password(user, attrs.get('current_password', '')):
                raise serializers.ValidationError(
                    {'current_password': 'Enter your current password to change your email.'}
                )
        prefs = attrs.get('preferences')
        if prefs is not None:
            clean_prefs = {}
            for k, v in prefs.items():
                if isinstance(k, str) and len(k) <= 40 and isinstance(v, (bool, str, int)):
                    clean_prefs[k] = v
            attrs['preferences'] = clean_prefs
        if 'doctor_profile' in attrs:
            if user.role != User.Role.DOCTOR:
                raise serializers.ValidationError({'doctor_profile': 'Only doctors have this profile.'})
            from .doctor_serializers import DoctorProfileUpdateSerializer

            sub = DoctorProfileUpdateSerializer(
                user.doctor_profile, data=attrs['doctor_profile'], partial=True
            )
            sub.is_valid(raise_exception=True)
            attrs['doctor_profile'] = sub
        profile = attrs.get('patient_profile')
        if profile is not None:
            if user.role != User.Role.PATIENT:
                raise serializers.ValidationError({'patient_profile': 'Only patients have this profile.'})
            patient_profile, _ = PatientProfile.objects.get_or_create(user=user)
            sub = PatientProfileSerializer(patient_profile, data=profile, partial=True, context=self.context)
            sub.is_valid(raise_exception=True)
            attrs['patient_profile'] = sub
        return attrs

    @transaction.atomic
    def save(self):
        user = self.context['request'].user
        data = self.validated_data
        if 'full_name' in data:
            user.first_name, user.last_name = services.split_full_name(data['full_name'])
        if 'phone_number' in data:
            user.phone_number = data['phone_number'] or None
        if 'national_id' in data:
            user.national_id = data['national_id']
        if 'email' in data:
            user.email = data['email'].lower()
        if user.role != User.Role.PATIENT:
            for field in ('job_title', 'department', 'work_location'):
                if field in data:
                    setattr(user, field, data[field])
        if 'profile_photo' in data:
            user.profile_photo = data['profile_photo'] or ''
        if 'preferences' in data:
            user.preferences = {**(user.preferences or {}), **data['preferences']}
        if 'doctor_profile' in data:
            doctor = data['doctor_profile'].save()
            if 'specialty' in data['doctor_profile'].validated_data:
                user.department = doctor.specialty.name
        user.save()
        if 'patient_profile' in data:
            data['patient_profile'].save()
        return user


# --------------------------------------------------------------------------
# user administration
# --------------------------------------------------------------------------


class UserListSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='display_name', read_only=True)
    governorate = serializers.CharField(source='patient_profile.governorate', read_only=True, default='')

    class Meta:
        model = User
        fields = [
            'id',
            'display_id',
            'full_name',
            'full_name_ar',
            'username',
            'email',
            'phone_number',
            'national_id',
            'role',
            'status',
            'job_title',
            'department',
            'work_location',
            'governorate',
            'date_joined',
            'last_login',
        ]


class UserWriteSerializer(serializers.Serializer):
    """Create (admin) or update (admin) a user of any role."""

    full_name = serializers.CharField(max_length=300)
    email = serializers.EmailField()
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=20)
    role = serializers.ChoiceField(choices=User.Role.choices)
    status = serializers.ChoiceField(choices=User.Status.choices, required=False)
    national_id = serializers.CharField(required=False, allow_blank=True, max_length=14)
    job_title = serializers.CharField(required=False, allow_blank=True, max_length=100)
    department = serializers.CharField(required=False, allow_blank=True, max_length=100)
    work_location = serializers.CharField(required=False, allow_blank=True, max_length=150)
    # create only
    password = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False, write_only=True)
    send_invitation = serializers.BooleanField(required=False, default=True)
    patient_profile = serializers.DictField(required=False)
    doctor = serializers.DictField(required=False)

    def validate_full_name(self, value):
        return services.validate_full_name(value)

    def validate_national_id(self, value):
        return validate_national_id_value(value, instance=self.instance)

    def validate_email(self, value):
        return validate_email_unique(value, self.instance)

    def validate_phone_number(self, value):
        return validate_phone_unique(value, self.instance)

    def validate_password(self, value):
        if not value:
            return ''
        return services.validate_password_strength(value)

    def validate(self, attrs):
        role = attrs.get('role')
        if self.instance is not None:
            if role is not None and role != self.instance.role:
                profile_roles = {User.Role.DOCTOR, User.Role.PATIENT}
                if self.instance.role in profile_roles or role in profile_roles:
                    raise serializers.ValidationError(
                        {'role': 'The role of a doctor or patient account cannot be changed.'}
                    )
            effective_role = role or self.instance.role
            if effective_role == User.Role.DOCTOR and attrs.get('doctor') is not None:
                from .doctor_serializers import DoctorWriteSerializer

                doctor_profile = getattr(self.instance, 'doctor_profile', None)
                sub = DoctorWriteSerializer(
                    doctor_profile,
                    data=attrs['doctor'],
                    partial=True,
                    context={**self.context, 'profile_only': True},
                )
                sub.is_valid(raise_exception=True)
                attrs['doctor'] = sub.validated_data
            elif attrs.get('doctor'):
                raise serializers.ValidationError({'doctor': 'Only for the doctor role.'})
            if effective_role == User.Role.PATIENT:
                require_patient_identifier(attrs, self.instance)
            if effective_role == User.Role.PATIENT and attrs.get('patient_profile') is not None:
                pp, _ = PatientProfile.objects.get_or_create(user=self.instance)
                sub = PatientProfileSerializer(
                    pp, data=attrs['patient_profile'], partial=True, context=self.context
                )
                sub.is_valid(raise_exception=True)
                attrs['patient_profile'] = sub
            return attrs

        if role == User.Role.DOCTOR:
            from .doctor_serializers import DoctorWriteSerializer

            sub = DoctorWriteSerializer(
                data=attrs.get('doctor') or {}, context={**self.context, 'profile_only': True}
            )
            sub.is_valid(raise_exception=True)
            attrs['doctor'] = sub.validated_data
        elif attrs.get('doctor'):
            raise serializers.ValidationError({'doctor': 'Only for the doctor role.'})
        if role == User.Role.PATIENT and attrs.get('patient_profile') is not None:
            sub = PatientProfileSerializer(data=attrs['patient_profile'], context=self.context)
            sub.is_valid(raise_exception=True)
            attrs['patient_profile'] = sub.validated_data
        return attrs

    @transaction.atomic
    def create(self, validated):
        role = validated['role']
        profile = {}
        if role == User.Role.DOCTOR:
            profile = dict(validated['doctor'])
            profile.setdefault('approval_status', DoctorProfile.Approval.APPROVED)
            profile.setdefault('slot_duration_minutes', get_setting('default_slot_duration'))
        elif role == User.Role.PATIENT:
            profile = dict(validated.get('patient_profile') or {})
        extra = {
            k: validated[k]
            for k in ('status', 'national_id', 'job_title', 'department', 'work_location')
            if k in validated
        }
        return services.create_user(
            role=role,
            email=validated['email'],
            password=validated.get('password') or None,
            full_name=validated['full_name'],
            phone_number=validated.get('phone_number'),
            invite=validated.get('send_invitation', True),
            profile=profile,
            **extra,
        )

    @transaction.atomic
    def update(self, user, validated):
        services.ensure_admin_remains(
            user, new_status=validated.get('status'), new_role=validated.get('role')
        )
        if 'full_name' in validated:
            user.first_name, user.last_name = services.split_full_name(validated['full_name'])
        if 'email' in validated:
            user.email = validated['email'].lower()
        if 'phone_number' in validated:
            user.phone_number = validated['phone_number'] or None
        for field in ('status', 'role', 'national_id', 'job_title', 'department', 'work_location'):
            if field in validated:
                setattr(user, field, validated[field])
        if validated.get('password'):
            user.set_password(validated['password'])
        user.is_staff = user.role == User.Role.ADMIN
        user.save()
        if user.role == User.Role.DOCTOR and 'doctor' in validated:
            doc_data = validated['doctor']
            doc_profile = getattr(user, 'doctor_profile', None)
            if doc_profile is not None:
                if 'specialty' in doc_data:
                    user.department = doc_data['specialty'].name
                    user.save(update_fields=['department'])
                for field, value in doc_data.items():
                    setattr(doc_profile, field, value)
                doc_profile.save()
        if user.role == User.Role.PATIENT and 'patient_profile' in validated:
            validated['patient_profile'].save()
        return user


class BulkActionSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=200)
    action = serializers.ChoiceField(choices=['activate', 'deactivate', 'delete'])


# --------------------------------------------------------------------------
# patients (directory used by reception / doctors)
# --------------------------------------------------------------------------


class PatientListSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='display_name', read_only=True)
    patient_id = serializers.CharField(source='display_id', read_only=True)
    gender = serializers.CharField(source='patient_profile.gender', read_only=True)
    age = serializers.IntegerField(source='patient_profile.age', read_only=True)
    governorate = serializers.CharField(source='patient_profile.governorate', read_only=True)
    total_visits = serializers.IntegerField(read_only=True)
    last_appointment = serializers.DateTimeField(read_only=True)

    class Meta:
        model = User
        fields = [
            'id',
            'patient_id',
            'full_name',
            'full_name_ar',
            'email',
            'phone_number',
            'status',
            'gender',
            'age',
            'governorate',
            'total_visits',
            'last_appointment',
            'date_joined',
        ]


class PatientWriteSerializer(serializers.Serializer):
    """Register / edit a patient record (reception and admin)."""

    full_name = serializers.CharField(max_length=300)
    phone_number = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False, write_only=True)
    national_id = serializers.CharField(required=False, allow_blank=True, max_length=14)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    gender = serializers.ChoiceField(choices=GENDERS, required=False, allow_blank=True)
    governorate = serializers.CharField(required=False, allow_blank=True, max_length=40)
    address = serializers.CharField(required=False, allow_blank=True)
    emergency_contact_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    emergency_contact_phone = serializers.CharField(required=False, allow_blank=True, max_length=20)

    PROFILE_FIELDS = (
        'date_of_birth',
        'gender',
        'governorate',
        'address',
        'emergency_contact_name',
        'emergency_contact_phone',
    )

    def validate(self, attrs):
        require_patient_identifier(attrs, self.instance)
        return attrs

    def validate_full_name(self, value):
        return services.validate_full_name(value)

    def validate_national_id(self, value):
        return validate_national_id_value(value, instance=self.instance)

    def validate_phone_number(self, value):
        return validate_phone_unique(value, self.instance)

    def validate_password(self, value):
        if not value:
            return ''
        return services.validate_password_strength(value)

    def validate_emergency_contact_phone(self, value):
        if not value:
            return ''
        try:
            return services.validate_strict_egyptian_phone(value, required=False)
        except serializers.ValidationError as exc:
            detail = exc.detail
            if isinstance(detail, dict) and 'phone_number' in detail:
                raise serializers.ValidationError(detail['phone_number'])
            raise

    def validate_date_of_birth(self, value):
        if value and value > dt.date.today():
            raise serializers.ValidationError('Date of birth cannot be in the future.')
        return value

    def validate_email(self, value):
        cleaned = (value or '').strip()
        return validate_email_unique(cleaned, self.instance) if cleaned else ''

    @transaction.atomic
    def create(self, validated):
        email = validated.get('email') or None
        raw_password = validated.get('password') or None
        profile = {f: validated[f] for f in self.PROFILE_FIELDS if f in validated}
        user = services.create_user(
            role=User.Role.PATIENT,
            email=email,
            password=raw_password,
            full_name=validated['full_name'],
            phone_number=validated['phone_number'],
            national_id=validated.get('national_id', ''),
            invite=bool(email) and not raw_password,
            profile=profile,
        )
        return user

    @transaction.atomic
    def update(self, user, validated):
        if 'full_name' in validated:
            user.first_name, user.last_name = services.split_full_name(validated['full_name'])
        if 'phone_number' in validated:
            user.phone_number = validated['phone_number']
        if validated.get('email'):
            user.email = validated['email'].lower()
        if 'national_id' in validated:
            user.national_id = validated['national_id']
        user.save()
        profile = user.patient_profile
        for f in self.PROFILE_FIELDS:
            if f in validated:
                setattr(profile, f, validated[f])
        profile.save()
        return user
