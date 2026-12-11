from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from accounts.models import DoctorProfile, PatientProfile, User
from accounts.services import profile_is_complete
from specialties.models import Specialty

PROFILE_MODELS = {User.Role.PATIENT: PatientProfile, User.Role.DOCTOR: DoctorProfile}
PROFILE_ACCESSORS = {User.Role.PATIENT: "patient_profile", User.Role.DOCTOR: "doctor_profile"}


class RegisterSerializer(serializers.ModelSerializer):
    """Patients and doctors register themselves. Receptionist/admin accounts are created by an admin."""

    role = serializers.ChoiceField(choices=[User.Role.PATIENT, User.Role.DOCTOR], default=User.Role.PATIENT)
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password", "phone_number", "role"]

    def validate(self, attrs):
        user = User(**{key: value for key, value in attrs.items() if key != "password"})
        validate_password(attrs["password"], user=user)  # Django's AUTH_PASSWORD_VALIDATORS
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class PatientProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientProfile
        fields = [
            "date_of_birth",
            "gender",
            "address",
            "emergency_contact_name",
            "emergency_contact_phone",
            "allergies",
            "chronic_conditions",
            "current_medications",
            "medical_history",
            "insurance_provider",
            "insurance_policy_number",
        ]


class DoctorProfileSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="user_id", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    full_name = serializers.CharField(source="user.display_name", read_only=True)
    specialty = serializers.PrimaryKeyRelatedField(queryset=Specialty.objects.filter(is_active=True))
    specialty_name = serializers.CharField(source="specialty.name", read_only=True)

    class Meta:
        model = DoctorProfile
        fields = [
            "id",
            "username",
            "full_name",
            "specialty",
            "specialty_name",
            "license_number",
            "bio",
            "consultation_fee",
            "slot_duration_minutes",
            "approval_status",
            "is_accepting_appointments",
        ]
        read_only_fields = ["approval_status"]  # only an admin may change it


PROFILE_SERIALIZERS = {User.Role.PATIENT: PatientProfileSerializer, User.Role.DOCTOR: DoctorProfileSerializer}


class LoginSerializer(TokenObtainPairSerializer):
    """Adds the role to the access token (a convenience for the frontend; the backend re-reads it from the database)."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        return token


class MeSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="display_name", read_only=True)
    profile = serializers.SerializerMethodField()
    profile_completed = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "full_name", "phone_number", "role", "profile", "profile_completed"]

    def get_profile(self, user):
        serializer = PROFILE_SERIALIZERS.get(user.role)
        if serializer is None:
            return None
        profile = getattr(user, PROFILE_ACCESSORS[user.role], None)
        return serializer(profile).data if profile is not None else None

    def get_profile_completed(self, user):
        return profile_is_complete(user)


class AdminUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, required=False)  # required when creating

    class Meta:
        model = User
        fields = ["id", "username", "email", "phone_number", "role", "is_active", "password", "date_joined", "last_login"]
        read_only_fields = ["date_joined", "last_login"]

    def validate(self, attrs):
        password = attrs.get("password")
        if self.instance is None and not password:
            raise serializers.ValidationError({"password": "This field is required."})
        if password:
            user = self.instance or User(**{key: value for key, value in attrs.items() if key != "password"})
            validate_password(password, user=user)
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save(update_fields=["password"])
        return user


class ReceptionPatientSerializer(PatientProfileSerializer):
    """Patient account + profile in one payload, so the front desk can register a walk-in or phone caller."""

    id = serializers.IntegerField(source="user_id", read_only=True)
    full_name = serializers.CharField(source="user.display_name", read_only=True)
    email = serializers.EmailField(source="user.email")
    first_name = serializers.CharField(source="user.first_name", required=False, allow_blank=True, default="")
    last_name = serializers.CharField(source="user.last_name", required=False, allow_blank=True, default="")
    phone_number = serializers.CharField(source="user.phone_number", required=False, allow_blank=True, default="")

    class Meta(PatientProfileSerializer.Meta):
        fields = ["id", "full_name", "email", "first_name", "last_name", "phone_number"] + PatientProfileSerializer.Meta.fields

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def create(self, validated_data):
        user_data = validated_data.pop("user")
        email = user_data.pop("email")
        with transaction.atomic():
            # No password: the account gets an unusable one and the patient sets it later ("forgot password").
            user = User.objects.create_user(username=email, email=email, role=User.Role.PATIENT, **user_data)
            return PatientProfile.objects.create(user=user, **validated_data)
