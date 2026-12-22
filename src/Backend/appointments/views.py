from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsStaffRole, is_staff_role
from core.utils import csv_response, date_range_bounds, local_today, month_range

from . import services
from .filters import apply_filters
from .models import Appointment, Payment, VisitRecord
from .serializers import (
    AppointmentCreateSerializer,
    AppointmentDetailSerializer,
    AppointmentListSerializer,
    CancelSerializer,
    ConfirmSerializer,
    PaymentRowSerializer,
    RescheduleSerializer,
    VisitRecordSerializer,
    payment_status,
)

BASE_QS = Appointment.objects.select_related(
    'patient__user',
    'doctor__user',
    'doctor__specialty',
    'payment',
    'payment__received_by',
)


def scope_to_user(qs, user):
    if user.role == User.Role.PATIENT:
        return qs.filter(patient_id=user.pk)
    if user.role == User.Role.DOCTOR:
        return qs.filter(doctor_id=user.pk)
    return qs  # admin / receptionist


class AppointmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = scope_to_user(BASE_QS, self.request.user)
        if self.action == 'retrieve':
            qs = qs.prefetch_related('history__changed_by').select_related('record', 'booked_by')
        return qs

    def get_serializer_class(self):
        return AppointmentDetailSerializer if self.action == 'retrieve' else AppointmentListSerializer

    # ---- list -----------------------------------------------------------
    def list(self, request, *args, **kwargs):
        base = scope_to_user(BASE_QS, request.user)
        qs = apply_filters(base, request.query_params)
        page = self.paginate_queryset(qs)
        response = self.get_paginated_response(self.get_serializer(page, many=True).data)
        # Tab counters (All / Pending / ...) ignore the status filter itself.
        counted = apply_filters(base, request.query_params, skip_status=True)
        counts = dict(counted.order_by().values_list('status').annotate(n=Count('pk')))
        response.data['counts'] = {
            'all': sum(counts.values()),
            **{s.value: counts.get(s.value, 0) for s in Appointment.Status},
        }
        return response

    @action(detail=False, methods=['get'], permission_classes=[IsStaffRole])
    def export(self, request):
        qs = apply_filters(BASE_QS, request.query_params).order_by('start_at')
        rows = [
            [
                a.code,
                a.patient.user.display_name,
                a.patient.user.phone_number or '',
                a.doctor.user.display_name,
                a.doctor.specialty.name,
                timezone.localtime(a.start_at).strftime('%Y-%m-%d %H:%M'),
                a.get_status_display(),
                payment_status(a),
                (a.payment.amount if hasattr(a, 'payment') else a.doctor.consultation_fee),
            ]
            for a in qs
        ]
        return csv_response(
            'appointments.csv',
            [
                'Appointment',
                'Patient',
                'Phone',
                'Doctor',
                'Specialty',
                'Start',
                'Status',
                'Payment',
                'Fee (EGP)',
            ],
            rows,
        )

    # ---- create ---------------------------------------------------------
    def create(self, request):
        serializer = AppointmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if request.user.role == User.Role.PATIENT:
            patient = request.user.patient_profile
            if data.get('patient') and data['patient'].pk != patient.pk:
                raise PermissionDenied('You can only book appointments for yourself.')
        elif is_staff_role(request.user):
            patient = data.get('patient')
            if patient is None:
                raise ValidationError({'patient': 'Select or register a patient first.'})
        else:
            raise PermissionDenied('Doctors cannot book appointments.')

        appt = services.book_appointment(
            patient=patient,
            doctor=data['doctor'],
            start_at=data['start_at'],
            booked_by=request.user,
            visit_type=data['visit_type'],
            reason_for_visit=data.get('reason_for_visit', ''),
        )
        appt = (
            BASE_QS.prefetch_related('history__changed_by')
            .select_related('record', 'booked_by')
            .get(pk=appt.pk)
        )
        return Response(
            AppointmentDetailSerializer(appt, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED,
        )

    # ---- transitions ----------------------------------------------------
    def _respond(self, appt):
        appt = (
            self.get_queryset()
            .prefetch_related('history__changed_by')
            .select_related('record', 'booked_by')
            .get(pk=appt.pk)
        )
        return Response(AppointmentDetailSerializer(appt, context=self.get_serializer_context()).data)

    def _require(self, appt, name):
        """Role check only; state rules (read-only, pending-only...) live in services."""
        user = self.request.user
        staff = is_staff_role(user)
        own_patient = user.role == User.Role.PATIENT and appt.patient_id == user.pk
        own_doctor = user.role == User.Role.DOCTOR and appt.doctor_id == user.pk
        allowed = {
            'reschedule': staff or own_patient,
            'cancel': staff or own_patient or own_doctor,
            'complete': staff or own_doctor,
        }[name]
        if not allowed:
            raise PermissionDenied('You cannot do this to this appointment.')

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        """Record payment and confirm the appointment (receptionist / admin)."""
        appt = self.get_object()
        if not is_staff_role(request.user):
            raise PermissionDenied('Only reception can confirm appointments.')
        serializer = ConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        appt = services.collect_payment_and_confirm(
            appt, by=request.user, method=d['method'], amount=d.get('amount'), notes=d.get('notes', '')
        )
        return self._respond(appt)

    @action(detail=True, methods=['post'])
    def reschedule(self, request, pk=None):
        appt = self.get_object()
        self._require(appt, 'reschedule')
        serializer = RescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appt = services.reschedule(
            appt,
            new_start_at=serializer.validated_data['start_at'],
            by=request.user,
            note=serializer.validated_data.get('reason', ''),
        )
        return self._respond(appt)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        appt = self.get_object()
        self._require(appt, 'cancel')
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        if request.user.role == User.Role.PATIENT and appt.start_at <= timezone.now():
            raise ValidationError('Past appointments cannot be cancelled.')
        if d['refund'] and not is_staff_role(request.user):
            raise PermissionDenied('Only reception can refund a payment.')
        appt = services.cancel(
            appt, by=request.user, reason=d['reason'], note=d.get('note', ''), refund=d['refund']
        )
        return self._respond(appt)

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        appt = self.get_object()
        self._require(appt, 'complete')
        appt = services.complete(appt, by=request.user)
        return self._respond(appt)

    # ---- clinical record -----------------------------------------------
    @action(detail=True, methods=['get', 'put', 'patch'])
    def record(self, request, pk=None):
        appt = self.get_object()
        user = request.user
        is_own_doctor = user.role == User.Role.DOCTOR and appt.doctor_id == user.pk
        if request.method == 'GET':
            if not (
                is_own_doctor
                or user.role == User.Role.ADMIN
                or (user.role == User.Role.PATIENT and appt.patient_id == user.pk)
            ):
                raise PermissionDenied()
            record = VisitRecord.objects.filter(appointment=appt).first()
            return Response(VisitRecordSerializer(record).data if record else {})
        if not is_own_doctor:
            raise PermissionDenied('Only the treating doctor can write the visit record.')
        if appt.status not in (Appointment.Status.CONFIRMED, Appointment.Status.COMPLETED):
            raise ValidationError('A visit record can be written once payment has been confirmed.')
        record = VisitRecord.objects.filter(appointment=appt).first()
        serializer = VisitRecordSerializer(record, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(appointment=appt, updated_by=user)
        return Response(serializer.data)


class MedicalRecordView(APIView):
    """Completed visits with their clinical notes.

    Patients see their own; a doctor passes ?patient=<id> for a patient they treat.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        qs = BASE_QS.filter(status=Appointment.Status.COMPLETED).select_related('record')
        if user.role == User.Role.PATIENT:
            qs = qs.filter(patient_id=user.pk)
        elif user.role == User.Role.DOCTOR:
            if not request.query_params.get('patient'):
                raise ValidationError({'patient': 'Required for doctors.'})
            qs = qs.filter(doctor_id=user.pk, patient_id=request.query_params['patient'])
        elif user.role == User.Role.ADMIN:
            if request.query_params.get('patient'):
                qs = qs.filter(patient_id=request.query_params['patient'])
        else:
            raise PermissionDenied('Reception cannot view medical records.')
        rows = []
        for a in qs.order_by('-start_at'):
            record = getattr(a, 'record', None) if hasattr(a, 'record') else None
            rows.append(
                {
                    'appointment': a.pk,
                    'code': a.code,
                    'start_at': a.start_at,
                    'doctor': a.doctor.user.display_name,
                    'specialty': a.doctor.specialty.name,
                    'record': VisitRecordSerializer(record).data if record else None,
                }
            )
        return Response({'count': len(rows), 'results': rows})


# --------------------------------------------------------------------------
# payments
# --------------------------------------------------------------------------


def payments_base():
    # paid / refunded receipts, plus visits that still owe the fee at reception
    return BASE_QS.filter(Q(payment__isnull=False) | ~Q(status=Appointment.Status.CANCELLED))


class PaymentListView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        from core.pagination import StandardPagination

        qs = apply_filters(payments_base(), request.query_params, receipts=True)
        qs = qs.order_by('-start_at', '-pk')
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(
            PaymentRowSerializer(page, many=True, context={'request': request}).data
        )


class PaymentSummaryView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        first, last = month_range(request.query_params.get('month'))
        start, end = date_range_bounds(first, last)
        paid = Payment.objects.filter(status=Payment.Status.PAID, paid_at__gte=start, paid_at__lt=end)
        totals = paid.aggregate(total=Sum('amount'), n=Count('pk'))
        owed = Appointment.objects.filter(
            status=Appointment.Status.PENDING,
            payment__isnull=True,
            start_at__gte=start,
            start_at__lt=end,
        ).select_related('doctor')
        outstanding = sum(a.doctor.consultation_fee for a in owed)
        today_start, today_end = date_range_bounds(local_today(), local_today())
        unpaid_today = Appointment.objects.filter(
            status=Appointment.Status.PENDING,
            payment__isnull=True,
            start_at__gte=today_start,
            start_at__lt=today_end,
        ).count()
        return Response(
            {
                'month': first.strftime('%Y-%m'),
                'total_revenue': totals['total'] or 0,
                'payments_count': totals['n'],
                'outstanding_amount': outstanding,
                'unpaid_appointments': owed.count(),
                'unpaid_today': unpaid_today,
            }
        )


class PaymentExportView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        qs = apply_filters(payments_base(), request.query_params, receipts=True).order_by('-start_at')
        rows = []
        for a in qs:
            p = a.payment if hasattr(a, 'payment') else None
            rows.append(
                [
                    p.receipt_number if p else '',
                    a.code,
                    a.patient.user.display_name,
                    a.doctor.user.display_name,
                    p.amount if p else a.doctor.consultation_fee,
                    p.method if p else '',
                    payment_status(a),
                    p.received_by.display_name if p else '',
                    timezone.localtime(p.paid_at).strftime('%Y-%m-%d %H:%M') if p else '',
                ]
            )
        return csv_response(
            'payments.csv',
            [
                'Receipt',
                'Appointment',
                'Patient',
                'Doctor',
                'Amount (EGP)',
                'Method',
                'Status',
                'Received by',
                'Paid at',
            ],
            rows,
        )
