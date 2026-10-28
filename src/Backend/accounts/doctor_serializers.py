from django.db import transaction
from rest_framework import serializers

from core.services import get_setting
from specialties.models import Specialty

from . import services
from .models import DoctorProfile, User
from .serializers import validate_email_unique


class DoctorSerializer(serializers.ModelSerializer):
    """Doctor directory entry. `include_private` adds fields only staff/self may see."""

    id = serializers.IntegerField(source='user_id', read_only=True)
    doctor_id = serializers.CharField(source='user.display_id', read_only=True)
    full_name = serializers.CharField(source='user.display_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)
    user_status = serializers.CharField(source='user.status', read_only=True)
    specialty = serializers.SerializerMethodField()
    working_days = serializers.SerializerMethodField()

    class Meta:
        model = DoctorProfile
        fields = [
            'id', 'doctor_id', 'full_name', 'email', 'phone_number', 'user_status',
            'specialty', 'consultation_fee', 'slot_duration_minutes', 'clinic',
            'years_of_experience', 'qualifications', 'languages', 'bio', 'clinical_interests',
            'approval_status', 'is_accepting_appointments', 'working_days', 'license_number',
        ]

    def get_specialty(self, doctor):
        return {'id': doctor.specialty_id, 'name': doctor.specialty.name}

    def get_working_days(self, doctor):
        return [
            {'weekday': s.weekday, 'start_time': s.start_time.strftime('%H:%M'),
             'end_time': s.end_time.strftime('%H:%M')}
            for s in doctor.schedules.all() if s.is_active
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get('include_private'):
            data.pop('license_number', None)
            data.pop('email', None)
            data.pop('phone_number', None)
            data.pop('user_status', None)
        return data


class DoctorSelfUpdateSerializer(serializers.ModelSerializer):
    """What a doctor may change on their own profile."""

    full_name = serializers.CharField(required=False, max_length=300)
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=20)

    class Meta:
        model = DoctorProfile
        fields = [
            'full_name', 'phone_number', 'bio', 'qualifications', 'languages',
            'years_of_experience', 'clinical_interests', 'consultation_fee',
            'is_accepting_appointments',
        ]

    @transaction.atomic
    def update(self, doctor, validated):
        user = doctor.user
        if 'full_name' in validated:
            user.first_name, user.last_name = services.split_full_name(validated.pop('full_name'))
        if 'phone_number' in validated:
            user.phone_number = validated.pop('phone_number') or None
        user.save()
        return super().update(doctor, validated)


class DoctorWriteSerializer(serializers.ModelSerializer):
    """Admin create / update of a doctor (account + profile in one request)."""

    specialty = serializers.PrimaryKeyRelatedField(queryset=Specialty.objects.all())
    full_name = serializers.CharField(max_length=300)
    email = serializers.EmailField()
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=20)
    status = serializers.ChoiceField(choices=User.Status.choices, required=False)
    password = serializers.CharField(required=False, write_only=True)
    send_invitation = serializers.BooleanField(required=False, default=True)

    USER_FIELDS = ('full_name', 'email', 'phone_number', 'status', 'password', 'send_invitation')

    class Meta:
        model = DoctorProfile
        fields = [
            'specialty', 'consultation_fee', 'slot_duration_minutes', 'license_number', 'bio',
            'clinic', 'years_of_experience', 'qualifications', 'languages', 'clinical_interests',
            'approval_status', 'is_accepting_appointments',
            'full_name', 'email', 'phone_number', 'status', 'password', 'send_invitation',
        ]

    def get_fields(self):
        fields = super().get_fields()
        if self.context.get('profile_only'):
            # nested inside user creation: account fields come from the parent
            for name in self.USER_FIELDS:
                fields.pop(name)
        return fields

    def validate_email(self, value):
        return validate_email_unique(value, self.instance.user if self.instance else None)

    def validate_password(self, value):
        return services.validate_password_strength(value)

    def validate_specialty(self, value):
        if not value.is_active:
            raise serializers.ValidationError('This specialty is not active.')
        return value

    @transaction.atomic
    def create(self, validated):
        user_data = {k: validated.pop(k) for k in self.USER_FIELDS if k in validated}
        validated.setdefault('approval_status', DoctorProfile.Approval.APPROVED)
        validated.setdefault('slot_duration_minutes', get_setting('default_slot_duration'))
        extra = {'status': user_data['status']} if 'status' in user_data else {}
        user = services.create_user(
            role=User.Role.DOCTOR,
            email=user_data['email'],
            password=user_data.get('password'),
            full_name=user_data['full_name'],
            phone_number=user_data.get('phone_number'),
            invite=user_data.get('send_invitation', True),
            profile=validated,
            **extra,
        )
        return user.doctor_profile

    @transaction.atomic
    def update(self, doctor, validated):
        user = doctor.user
        if 'status' in validated:
            services.ensure_admin_remains(user, new_status=validated['status'])
        user_data = {k: validated.pop(k) for k in self.USER_FIELDS if k in validated}
        if 'full_name' in user_data:
            user.first_name, user.last_name = services.split_full_name(user_data['full_name'])
        if 'email' in user_data:
            user.email = user_data['email'].lower()
        if 'phone_number' in user_data:
            user.phone_number = user_data['phone_number'] or None
        if 'status' in user_data:
            user.status = user_data['status']
        user.save()
        return super().update(doctor, validated)
