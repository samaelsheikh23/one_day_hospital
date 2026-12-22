from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import DoctorProfile, User
from accounts.permissions import IsStaffOrDoctor, is_staff_role
from appointments.models import Appointment
from core.exceptions import Conflict
from core.utils import day_bounds, local_today, parse_date

from . import services
from .models import BlockedSlot, DoctorSchedule, ScheduleOverride
from .serializers import BlockedSlotSerializer, OverrideSerializer, WindowSerializer


def get_doctor(pk):
    return get_object_or_404(
        DoctorProfile.objects.select_related('user', 'specialty'),
        pk=pk,
        user__deleted_at__isnull=True,
    )


def can_edit_schedule(user, doctor):
    return user.role == User.Role.ADMIN or (user.role == User.Role.DOCTOR and user.pk == doctor.pk)


def can_block_slots(user, doctor):
    return can_edit_schedule(user, doctor) or user.role == User.Role.RECEPTIONIST


def serialize_slot(slot, *, staff):
    data = {
        'start_at': slot['start_at'],
        'end_at': slot['end_at'],
        'status': slot['status'],
    }
    if staff:
        data['appointment_id'] = slot['appointment_id']
    return data


class WeeklyScheduleView(APIView):
    """GET (public) / PUT (admin or the doctor) the weekly working windows."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method == 'GET' else [IsAuthenticated()]

    def get(self, request, pk):
        doctor = get_doctor(pk)
        windows = DoctorSchedule.objects.filter(doctor=doctor)
        return Response(WindowSerializer(windows, many=True).data)

    @transaction.atomic
    def put(self, request, pk):
        doctor = get_doctor(pk)
        if not can_edit_schedule(request.user, doctor):
            raise PermissionDenied()
        payload = request.data.get('windows') if isinstance(request.data, dict) else request.data
        serializer = WindowSerializer(data=payload, many=True)
        serializer.is_valid(raise_exception=True)

        by_day = {}
        for w in serializer.validated_data:
            for other in by_day.setdefault(w['weekday'], []):
                if w['start_time'] < other['end_time'] and other['start_time'] < w['end_time']:
                    raise ValidationError({'windows': 'Working windows on the same day cannot overlap.'})
            by_day[w['weekday']].append(w)

        DoctorSchedule.objects.filter(doctor=doctor).delete()
        DoctorSchedule.objects.bulk_create(
            [DoctorSchedule(doctor=doctor, **w) for w in serializer.validated_data]
        )
        outside = services.live_appointments_outside_schedule(doctor)
        return Response(
            {
                'windows': WindowSerializer(DoctorSchedule.objects.filter(doctor=doctor), many=True).data,
                'affected_appointments': [
                    {
                        'id': a.id,
                        'code': a.code,
                        'start_at': a.start_at,
                        'patient': a.patient.user.display_name,
                    }
                    for a in outside
                ],
            }
        )


class OverrideListView(APIView):
    permission_classes = [IsStaffOrDoctor]

    def get(self, request, pk):
        doctor = get_doctor(pk)
        if request.user.role == User.Role.DOCTOR and request.user.pk != doctor.pk:
            raise PermissionDenied()
        since = (
            parse_date(request.query_params['from'], 'from')
            if 'from' in request.query_params
            else local_today()
        )
        qs = ScheduleOverride.objects.filter(doctor=doctor, date__gte=since)
        return Response(OverrideSerializer(qs, many=True).data)

    @transaction.atomic
    def post(self, request, pk):
        doctor = get_doctor(pk)
        if not can_edit_schedule(request.user, doctor):
            raise PermissionDenied()
        serializer = OverrideSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        date = serializer.validated_data['date']
        if ScheduleOverride.objects.filter(doctor=doctor, date=date).exists():
            raise Conflict('This date already has an override. Delete it first.')
        override = serializer.save(doctor=doctor)
        start, end = day_bounds(date)
        affected = Appointment.objects.filter(
            doctor=doctor,
            status__in=Appointment.ACTIVE_STATUSES,
            start_at__gte=start,
            start_at__lt=end,
        ).count()
        return Response(
            {**OverrideSerializer(override).data, 'affected_appointments': affected},
            status=status.HTTP_201_CREATED,
        )


class OverrideDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk, override_id):
        doctor = get_doctor(pk)
        if not can_edit_schedule(request.user, doctor):
            raise PermissionDenied()
        get_object_or_404(ScheduleOverride, pk=override_id, doctor=doctor).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SlotListView(APIView):
    """Bookable slots for one doctor on one date (public: patients browse before login)."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        doctor = get_doctor(pk)
        date = parse_date(request.query_params.get('date'))
        staff = request.user.is_authenticated and is_staff_role(request.user)
        slots = services.generate_slots(doctor, date)
        return Response(
            {
                'doctor': doctor.pk,
                'date': date,
                'slot_duration_minutes': doctor.slot_duration_minutes,
                'slots': [serialize_slot(s, staff=staff) for s in slots],
            }
        )


class BlockedSlotView(APIView):
    permission_classes = [IsStaffOrDoctor]

    def get(self, request, pk):
        doctor = get_doctor(pk)
        if not can_block_slots(request.user, doctor):
            raise PermissionDenied()
        qs = BlockedSlot.objects.filter(doctor=doctor, start_at__gte=timezone.now())
        return Response(BlockedSlotSerializer(qs, many=True).data)

    @transaction.atomic
    def post(self, request, pk):
        doctor = get_doctor(pk)
        if not can_block_slots(request.user, doctor):
            raise PermissionDenied()
        serializer = BlockedSlotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        start_at = serializer.validated_data['start_at']
        services.check_slot_bookable(doctor, start_at)  # must be a real, free, future slot
        slot = serializer.save(doctor=doctor, created_by=request.user)
        return Response(BlockedSlotSerializer(slot).data, status=status.HTTP_201_CREATED)


class BlockedSlotDetailView(APIView):
    permission_classes = [IsStaffOrDoctor]

    def delete(self, request, pk, slot_id):
        doctor = get_doctor(pk)
        if not can_block_slots(request.user, doctor):
            raise PermissionDenied()
        get_object_or_404(BlockedSlot, pk=slot_id, doctor=doctor).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ScheduleOverviewView(APIView):
    """All doctors' availability for one day (the reception 'Doctors' schedules' board)."""

    permission_classes = [IsStaffOrDoctor]

    def get(self, request):
        date = parse_date(request.query_params['date']) if 'date' in request.query_params else local_today()
        doctors = (
            DoctorProfile.objects.filter(
                user__deleted_at__isnull=True,
                user__status=User.Status.ACTIVE,
                approval_status=DoctorProfile.Approval.APPROVED,
            )
            .select_related('user', 'specialty')
            .order_by('user__first_name', 'user__last_name')
        )
        if request.user.role == User.Role.DOCTOR:
            doctors = doctors.filter(pk=request.user.pk)
        if request.query_params.get('specialty'):
            doctors = doctors.filter(specialty_id=request.query_params['specialty'])
        q = request.query_params.get('q', '').strip()
        if q:
            from django.db.models import Q

            doctors = doctors.filter(
                Q(user__first_name__icontains=q)
                | Q(user__last_name__icontains=q)
                | Q(user__email__icontains=q)
            )

        include_slots = request.query_params.get('include_slots') in ('1', 'true')
        rows = []
        for doctor in doctors:
            slots = services.generate_slots(doctor, date)
            windows = services.windows_for_date(doctor, date)
            counts = {
                k: sum(1 for s in slots if s['status'] == k)
                for k in ('available', 'booked', 'blocked', 'past')
            }
            row = {
                'id': doctor.pk,
                'full_name': doctor.user.display_name,
                'specialty': {'id': doctor.specialty_id, 'name': doctor.specialty.name},
                'clinic': doctor.clinic,
                'on_duty': bool(windows),
                'hours': [
                    {'start': s.strftime('%H:%M'), 'end': e.strftime('%H:%M')}
                    for s, e in ((timezone.localtime(s), timezone.localtime(e)) for s, e in windows)
                ],
                'total_slots': len(slots),
                **counts,
            }
            if include_slots:
                row['slots'] = [serialize_slot(s, staff=True) for s in slots]
            rows.append(row)
        return Response(
            {
                'date': date,
                'doctors_on_duty': sum(1 for r in rows if r['on_duty']),
                'doctors': rows,
            }
        )
