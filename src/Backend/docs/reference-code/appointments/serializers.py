from rest_framework import serializers

from accounts.models import DoctorProfile, User
from accounts.serializers import PatientProfileSerializer
from appointments import services
from appointments.availability import list_day_slots, next_available_at
from appointments.models import Appointment, AppointmentHistory, Payment


class BookAppointmentSerializer(serializers.Serializer):
    """POST /api/appointments/. The end time is never sent by the client: the server derives it."""

    doctor = serializers.IntegerField(source="doctor_id")
    start_at = serializers.DateTimeField()
    reason_for_visit = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    patient = serializers.IntegerField(source="patient_id", required=False)  # staff only
    channel = serializers.ChoiceField(choices=Appointment.Channel.choices, required=False)  # staff only

    def validate(self, attrs):
        user = self.context["request"].user
        if user.role in (User.Role.RECEPTIONIST, User.Role.ADMIN):
            if not attrs.get("patient_id"):
                raise serializers.ValidationError({"patient": "Staff must book on behalf of a patient."})
            if attrs.get("channel") == Appointment.Channel.ONLINE:
                raise serializers.ValidationError({"channel": "Staff bookings are 'walk_in' or 'phone'."})
            attrs.setdefault("channel", Appointment.Channel.WALK_IN)
        return attrs


class RescheduleSerializer(serializers.Serializer):
    new_start_at = serializers.DateTimeField()


class ConfirmSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0, required=False, allow_null=True)
    method = serializers.ChoiceField(choices=Payment.Method.choices, default=Payment.Method.CASH)
    notes = serializers.CharField(required=False, allow_blank=True)


class CancelSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(choices=Appointment.CancellationReason.choices, required=False)


class AppointmentDoctorSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="user_id", read_only=True)
    full_name = serializers.CharField(source="user.display_name", read_only=True)
    specialty = serializers.CharField(source="specialty.name", read_only=True)

    class Meta:
        model = DoctorProfile
        fields = ["id", "full_name", "specialty"]


class AppointmentPatientSerializer(PatientProfileSerializer):
    """The patient's profile and medical information, as shown to the assigned doctor and the front desk."""

    id = serializers.IntegerField(source="user_id", read_only=True)
    full_name = serializers.CharField(source="user.display_name", read_only=True)
    phone_number = serializers.CharField(source="user.phone_number", read_only=True)
    age = serializers.IntegerField(read_only=True)

    class Meta(PatientProfileSerializer.Meta):
        fields = ["id", "full_name", "phone_number", "age"] + PatientProfileSerializer.Meta.fields


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ["amount", "method", "status", "paid_at", "notes"]


class AppointmentSerializer(serializers.ModelSerializer):
    doctor = AppointmentDoctorSerializer(read_only=True)
    patient = AppointmentPatientSerializer(read_only=True)
    payment = PaymentSerializer(read_only=True)  # null until the offline payment is recorded
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "id",
            "doctor",
            "patient",
            "start_at",
            "end_at",
            "status",
            "channel",
            "reason_for_visit",
            "payment",
            "allowed_actions",
            "confirmed_at",
            "completed_at",
            "cancelled_at",
            "cancellation_reason",
            "created_at",
        ]

    def get_allowed_actions(self, appointment):
        return services.allowed_actions(appointment, self.context["request"].user)


class AppointmentHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source="changed_by.display_name", read_only=True)

    class Meta:
        model = AppointmentHistory
        fields = ["action", "from_status", "to_status", "from_start_at", "to_start_at", "changed_by", "changed_by_name", "note", "created_at"]


class SlotSerializer(serializers.Serializer):
    start_at = serializers.DateTimeField()
    end_at = serializers.DateTimeField()
    status = serializers.ChoiceField(choices=["available", "booked", "past"])


class DoctorListSerializer(serializers.ModelSerializer):
    """Doctor card for the booking flow. `slots` is filled only when the request has ?date=YYYY-MM-DD."""

    id = serializers.IntegerField(source="user_id", read_only=True)
    full_name = serializers.CharField(source="user.display_name", read_only=True)
    specialty = serializers.CharField(source="specialty.name", read_only=True)
    specialty_id = serializers.IntegerField(read_only=True)
    slots = serializers.SerializerMethodField()
    next_available_at = serializers.SerializerMethodField()

    class Meta:
        model = DoctorProfile
        fields = [
            "id",
            "full_name",
            "specialty",
            "specialty_id",
            "bio",
            "consultation_fee",
            "slot_duration_minutes",
            "next_available_at",
            "slots",
        ]

    def get_slots(self, doctor):
        day = self.context.get("day")
        return SlotSerializer(list_day_slots(doctor, day), many=True).data if day else None

    def get_next_available_at(self, doctor):
        if self.context.get("day"):
            return None
        value = next_available_at(doctor)
        return serializers.DateTimeField().to_representation(value) if value else None
