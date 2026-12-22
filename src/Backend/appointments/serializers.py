from django.utils import timezone
from rest_framework import serializers

from accounts.models import DoctorProfile, PatientProfile, User
from accounts.permissions import is_staff_role
from accounts.serializers import PatientProfileSerializer

from .models import Appointment, AppointmentHistory, Payment, VisitRecord


def payment_status(appt):
    payment = getattr(appt, 'payment', None) if hasattr(appt, 'payment') else None
    return payment.status if payment else 'unpaid'


def available_actions(appt, user):
    actions = []
    staff = is_staff_role(user)
    own_patient = user.role == User.Role.PATIENT and appt.patient_id == user.pk
    own_doctor = user.role == User.Role.DOCTOR and appt.doctor_id == user.pk
    if appt.status == Appointment.Status.PENDING and staff:
        actions.append('confirm')
    if appt.is_live and (staff or own_patient):
        actions.append('reschedule')
    if appt.is_live and (staff or own_doctor or (own_patient and appt.start_at > timezone.now())):
        actions.append('cancel')
    if appt.status == Appointment.Status.CONFIRMED and (staff or own_doctor):
        actions.append('complete')
    if own_doctor and appt.status in (Appointment.Status.CONFIRMED, Appointment.Status.COMPLETED):
        actions.append('write_record')
    return actions


class AppointmentListSerializer(serializers.ModelSerializer):
    code = serializers.CharField(read_only=True)
    patient = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()
    fee = serializers.SerializerMethodField()
    cancellation_reason_label = serializers.CharField(
        source='get_cancellation_reason_display', read_only=True
    )

    class Meta:
        model = Appointment
        fields = [
            'id',
            'code',
            'patient',
            'doctor',
            'start_at',
            'end_at',
            'status',
            'payment_status',
            'fee',
            'channel',
            'visit_type',
            'reason_for_visit',
            'cancellation_reason',
            'cancellation_reason_label',
            'created_at',
        ]

    def get_patient(self, appt):
        user = appt.patient.user
        data = {
            'id': user.pk,
            'patient_id': user.display_id,
            'full_name': user.display_name,
            'full_name_ar': user.full_name_ar,
            'phone_number': user.phone_number,
        }
        request = self.context.get('request')
        if request is not None and request.user.role in (
            User.Role.ADMIN,
            User.Role.RECEPTIONIST,
            User.Role.PATIENT,
        ):
            data['email'] = user.email
        profile = appt.patient
        data['gender'] = profile.gender
        data['age'] = profile.age
        return data

    def get_doctor(self, appt):
        doctor = appt.doctor
        return {
            'id': doctor.pk,
            'full_name': doctor.user.display_name,
            'specialty': {'id': doctor.specialty_id, 'name': doctor.specialty.name},
            'clinic': doctor.clinic,
        }

    def get_payment_status(self, appt):
        return payment_status(appt)

    def get_fee(self, appt):
        payment = getattr(appt, 'payment', None) if hasattr(appt, 'payment') else None
        return str(payment.amount if payment else appt.doctor.consultation_fee)


class PaymentSerializer(serializers.ModelSerializer):
    receipt_number = serializers.CharField(read_only=True)
    received_by = serializers.CharField(source='received_by.display_name', read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id',
            'receipt_number',
            'amount',
            'method',
            'status',
            'received_by',
            'paid_at',
            'refunded_at',
            'notes',
        ]


class HistorySerializer(serializers.ModelSerializer):
    changed_by = serializers.CharField(source='changed_by.display_name', read_only=True)

    class Meta:
        model = AppointmentHistory
        fields = [
            'id',
            'action',
            'from_status',
            'to_status',
            'from_start_at',
            'to_start_at',
            'note',
            'changed_by',
            'created_at',
        ]


class VisitRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = VisitRecord
        fields = ['diagnosis', 'prescription', 'notes', 'updated_at']
        read_only_fields = ['updated_at']


class AppointmentDetailSerializer(AppointmentListSerializer):
    payment = serializers.SerializerMethodField()
    history = HistorySerializer(many=True, read_only=True)
    booked_by = serializers.CharField(source='booked_by.display_name', read_only=True)
    patient_profile = serializers.SerializerMethodField()
    record = serializers.SerializerMethodField()
    actions = serializers.SerializerMethodField()

    class Meta(AppointmentListSerializer.Meta):
        fields = AppointmentListSerializer.Meta.fields + [
            'payment',
            'history',
            'booked_by',
            'confirmed_at',
            'completed_at',
            'cancelled_at',
            'patient_profile',
            'record',
            'actions',
        ]

    def get_payment(self, appt):
        payment = getattr(appt, 'payment', None) if hasattr(appt, 'payment') else None
        return PaymentSerializer(payment).data if payment else None

    def _user(self):
        return self.context['request'].user

    def get_patient_profile(self, appt):
        user = self._user()
        # Medical details: the patient, their doctor on this visit, and administrators.
        medical = (
            user.role == User.Role.ADMIN
            or (user.role == User.Role.PATIENT and appt.patient_id == user.pk)
            or (user.role == User.Role.DOCTOR and appt.doctor_id == user.pk)
        )
        return PatientProfileSerializer(appt.patient, context={'include_medical': medical}).data

    def get_record(self, appt):
        user = self._user()
        allowed = (
            user.role == User.Role.ADMIN
            or (user.role == User.Role.PATIENT and appt.patient_id == user.pk)
            or (user.role == User.Role.DOCTOR and appt.doctor_id == user.pk)
        )
        record = getattr(appt, 'record', None) if hasattr(appt, 'record') else None
        return VisitRecordSerializer(record).data if allowed and record else None

    def get_actions(self, appt):
        return available_actions(appt, self._user())


class AppointmentCreateSerializer(serializers.Serializer):
    doctor = serializers.PrimaryKeyRelatedField(
        queryset=DoctorProfile.objects.select_related('user', 'specialty')
    )
    start_at = serializers.DateTimeField()
    patient = serializers.PrimaryKeyRelatedField(
        queryset=PatientProfile.objects.select_related('user'), required=False
    )
    visit_type = serializers.ChoiceField(
        choices=Appointment.VisitType.choices, default=Appointment.VisitType.NEW
    )
    reason_for_visit = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class RescheduleSerializer(serializers.Serializer):
    start_at = serializers.DateTimeField()
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)


class CancelSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(choices=Appointment.CancellationReason.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)
    refund = serializers.BooleanField(required=False, default=False)


class ConfirmSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=Payment.Method.choices, default=Payment.Method.CASH)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, min_value=0)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500)


class PaymentRowSerializer(AppointmentListSerializer):
    """One row of the payments table: paid receipts and unpaid (offline due) visits."""

    receipt_number = serializers.SerializerMethodField()
    method = serializers.SerializerMethodField()
    received_by = serializers.SerializerMethodField()
    paid_at = serializers.SerializerMethodField()

    class Meta(AppointmentListSerializer.Meta):
        fields = [
            'id',
            'code',
            'receipt_number',
            'patient',
            'doctor',
            'start_at',
            'fee',
            'method',
            'payment_status',
            'received_by',
            'paid_at',
            'status',
        ]

    def _payment(self, appt):
        return getattr(appt, 'payment', None) if hasattr(appt, 'payment') else None

    def get_receipt_number(self, appt):
        p = self._payment(appt)
        return p.receipt_number if p else None

    def get_method(self, appt):
        p = self._payment(appt)
        return p.method if p else None

    def get_received_by(self, appt):
        p = self._payment(appt)
        return p.received_by.display_name if p else None

    def get_paid_at(self, appt):
        p = self._payment(appt)
        return p.paid_at if p else None
