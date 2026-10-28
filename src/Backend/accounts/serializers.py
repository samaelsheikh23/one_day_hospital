import datetime as dt
import re

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.services import get_setting
from specialties.models import Specialty

from . import services
from .models import DoctorProfile, PatientProfile, User

GENDERS = ['male', 'female', 'other']
BLOOD_TYPES = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'Unknown']
MEDICAL_FIELDS = (
    'blood_type', 'allergies', 'chronic_conditions', 'current_medications', 'medical_history',
)


def validate_national_id_value(value):
    if value and not re.fullmatch(r'\d{14}', value):
        raise serializers.ValidationError('National ID must be exactly 14 digits.')
    return value


def validate_email_unique(value, instance=None):
    qs = User.objects.filter(email__iexact=value)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError('A user with this email already exists.')
    return value.lower()


# --------------------------------------------------------------------------
# auth
# --------------------------------------------------------------------------

class PatientRegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(write_only=True)
    full_name = serializers.CharField(required=False, allow_blank=True, max_length=300)
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=20)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'phone_number', 'full_name', 'role']
        read_only_fields = ['id', 'role']
        extra_kwargs = {'username': {'required': False}}

    def validate_email(self, value):
        return validate_email_unique(value)

    def validate_password(self, value):
        return services.validate_password_strength(value)

    def create(self, validated_data):
        return services.create_user(
            role=User.Role.PATIENT,
            email=validated_data['email'],
            password=validated_data['password'],
            full_name=validated_data.get('full_name', ''),
            phone_number=validated_data.get('phone_number'),
            username=validated_data.get('username'),
        )

    def to_representation(self, instance):
        return {
            'id': instance.id,
            'username': instance.username,
            'email': instance.email,
            'full_name': instance.display_name,
            'phone_number': instance.phone_number,
            'role': instance.role,
        }


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Log in with email + password. An optional `portal` pins the expected role."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'] = serializers.EmailField(required=False, write_only=True)
        self.fields['portal'] = serializers.ChoiceField(
            choices=User.Role.choices, required=False, write_only=True
        )
        self.fields[self.username_field].required = False

    def validate(self, attrs):
        email = attrs.get('email')
        if email:
            user = User.objects.filter(email__iexact=email).first()
            attrs[self.username_field] = user.username if user else email
        elif not attrs.get(self.username_field):
            raise serializers.ValidationError({'email': 'Email is required.'})

        portal = attrs.get('portal')
        data = super().validate(attrs)
        if portal and self.user.role != portal:
            # Same message as a wrong password so roles can't be probed.
            raise AuthenticationFailed(self.error_messages['no_active_account'], 'no_active_account')
        data['user'] = MeSerializer(self.user).data
        return data


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True, required=False)

    def validate(self, attrs):
        user = self.context['request'].user
        if not user.check_password(attrs['current_password']):
            raise serializers.ValidationError({'current_password': 'Current password is incorrect.'})
        if attrs.get('confirm_password') not in (None, attrs['new_password']):
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        services.validate_password_strength(attrs['new_password'])
        if user.check_password(attrs['new_password']):
            raise serializers.ValidationError(
                {'new_password': 'Your new password must be different from the current one.'})
        return attrs


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class VerifyCodeSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r'^\d{6}$', error_messages={'invalid': 'Enter the 6-digit code.'})


class ResetPasswordSerializer(VerifyCodeSerializer):
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True, required=False)

    def validate(self, attrs):
        if attrs.get('confirm_password') not in (None, attrs['new_password']):
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        return attrs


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
                    {f: 'Only the patient or an administrator can change medical information.'
                     for f in blocked})
        return attrs


class MeSerializer(serializers.ModelSerializer):
    """The signed-in user, with the profile that matches their role."""

    full_name = serializers.CharField(source='display_name', read_only=True)
    patient_profile = serializers.SerializerMethodField()
    doctor_profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'display_id', 'username', 'email', 'phone_number', 'role', 'status',
            'first_name', 'last_name', 'full_name', 'national_id', 'job_title', 'department',
            'work_location', 'date_joined', 'last_login', 'patient_profile', 'doctor_profile',
        ]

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
    current_password = serializers.CharField(required=False, write_only=True)
    patient_profile = serializers.DictField(required=False)

    def validate_national_id(self, value):
        return validate_national_id_value(value)

    def validate(self, attrs):
        user = self.context['request'].user
        email = attrs.get('email')
        if email and email.lower() != user.email.lower():
            validate_email_unique(email, user)
            if not user.check_password(attrs.get('current_password', '')):
                raise serializers.ValidationError(
                    {'current_password': 'Enter your current password to change your email.'})
        profile = attrs.get('patient_profile')
        if profile is not None:
            if user.role != User.Role.PATIENT:
                raise serializers.ValidationError({'patient_profile': 'Only patients have this profile.'})
            sub = PatientProfileSerializer(
                user.patient_profile, data=profile, partial=True, context=self.context)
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
        user.save()
        if 'patient_profile' in data:
            data['patient_profile'].save()
        return user


# --------------------------------------------------------------------------
# user administration
# --------------------------------------------------------------------------

class UserListSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='display_name', read_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'display_id', 'full_name', 'username', 'email', 'phone_number',
            'role', 'status', 'date_joined', 'last_login',
        ]


class UserDetailSerializer(MeSerializer):
    pass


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
    password = serializers.CharField(required=False, write_only=True)
    send_invitation = serializers.BooleanField(required=False, default=True)
    patient_profile = serializers.DictField(required=False)
    doctor = serializers.DictField(required=False)

    def validate_national_id(self, value):
        return validate_national_id_value(value)

    def validate_email(self, value):
        return validate_email_unique(value, self.instance)

    def validate_password(self, value):
        return services.validate_password_strength(value)

    def validate(self, attrs):
        role = attrs.get('role')
        if self.instance is not None:
            if role != self.instance.role:
                profile_roles = {User.Role.DOCTOR, User.Role.PATIENT}
                if self.instance.role in profile_roles or role in profile_roles:
                    raise serializers.ValidationError(
                        {'role': 'The role of a doctor or patient account cannot be changed.'})
            return attrs

        if role == User.Role.DOCTOR:
            from .doctor_serializers import DoctorWriteSerializer
            sub = DoctorWriteSerializer(data=attrs.get('doctor') or {}, context={
                **self.context, 'profile_only': True})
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
        extra = {k: validated[k] for k in (
            'status', 'national_id', 'job_title', 'department', 'work_location') if k in validated}
        return services.create_user(
            role=role,
            email=validated['email'],
            password=validated.get('password'),
            full_name=validated['full_name'],
            phone_number=validated.get('phone_number'),
            invite=validated.get('send_invitation', True),
            profile=profile,
            **extra,
        )

    @transaction.atomic
    def update(self, user, validated):
        services.ensure_admin_remains(
            user, new_status=validated.get('status'), new_role=validated.get('role'))
        if 'full_name' in validated:
            user.first_name, user.last_name = services.split_full_name(validated['full_name'])
        if 'email' in validated:
            user.email = validated['email'].lower()
        if 'phone_number' in validated:
            user.phone_number = validated['phone_number'] or None
        for field in ('status', 'role', 'national_id', 'job_title', 'department', 'work_location'):
            if field in validated:
                setattr(user, field, validated[field])
        user.is_staff = user.role == User.Role.ADMIN
        user.save()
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
    total_visits = serializers.IntegerField(read_only=True)
    last_appointment = serializers.DateTimeField(read_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'patient_id', 'full_name', 'email', 'phone_number', 'status',
            'gender', 'age', 'total_visits', 'last_appointment', 'date_joined',
        ]


class PatientWriteSerializer(serializers.Serializer):
    """Register / edit a patient record (reception and admin)."""

    full_name = serializers.CharField(max_length=300)
    phone_number = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    national_id = serializers.CharField(required=False, allow_blank=True, max_length=14)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    gender = serializers.ChoiceField(choices=GENDERS, required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    emergency_contact_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    emergency_contact_phone = serializers.CharField(required=False, allow_blank=True, max_length=20)

    PROFILE_FIELDS = ('date_of_birth', 'gender', 'address',
                      'emergency_contact_name', 'emergency_contact_phone')

    def validate_national_id(self, value):
        return validate_national_id_value(value)

    def validate_date_of_birth(self, value):
        if value and value > dt.date.today():
            raise serializers.ValidationError('Date of birth cannot be in the future.')
        return value

    def validate_email(self, value):
        return validate_email_unique(value, self.instance) if value else value

    @transaction.atomic
    def create(self, validated):
        # Walk-in patients may have no email: give them a placeholder login that
        # can never receive mail until reception adds a real address.
        email = validated.get('email') or None
        if not email:
            email = f"patient.{timezone.now().strftime('%Y%m%d%H%M%S%f')}@no-email.invalid"
        profile = {f: validated[f] for f in self.PROFILE_FIELDS if f in validated}
        user = services.create_user(
            role=User.Role.PATIENT,
            email=email,
            full_name=validated['full_name'],
            phone_number=validated['phone_number'],
            national_id=validated.get('national_id', ''),
            invite=bool(validated.get('email')),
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
