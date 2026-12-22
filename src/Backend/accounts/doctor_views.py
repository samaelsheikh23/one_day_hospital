from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.pagination import StandardPagination
from schedules.models import DoctorSchedule

from . import services
from .doctor_serializers import DoctorSelfUpdateSerializer, DoctorSerializer, DoctorWriteSerializer
from .models import DoctorProfile, User
from .permissions import IsAdmin, is_staff_role


def doctor_queryset(user, params):
    qs = (
        DoctorProfile.objects.select_related('user', 'specialty')
        .prefetch_related(
            Prefetch('schedules', queryset=DoctorSchedule.objects.order_by('weekday', 'start_time'))
        )
        .filter(user__deleted_at__isnull=True)
    )

    is_admin = user.is_authenticated and user.role == User.Role.ADMIN
    # The public directory only lists doctors patients can actually book.
    if not is_admin:
        qs = qs.filter(
            approval_status=DoctorProfile.Approval.APPROVED,
            user__status=User.Status.ACTIVE,
            specialty__is_active=True,
        )
    elif params.get('status'):
        qs = qs.filter(user__status=params['status'])

    if params.get('specialty'):
        qs = qs.filter(specialty_id=params['specialty'])
    q = (params.get('q') or params.get('search') or '').strip()
    if q:
        qs = qs.filter(
            Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(specialty__name__icontains=q)
            | (Q(user__email__icontains=q) if is_admin else Q())
        )
    return qs.order_by('user__first_name', 'user__last_name')


def private_context(request, doctor=None):
    user = request.user
    include = user.is_authenticated and (is_staff_role(user) or (doctor is not None and user.pk == doctor.pk))
    return {'request': request, 'include_private': include}


class DoctorListCreateView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == 'GET' else [IsAdmin()]

    def get(self, request):
        qs = doctor_queryset(request.user, request.query_params)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(
            DoctorSerializer(page, many=True, context=private_context(request)).data
        )

    def post(self, request):
        serializer = DoctorWriteSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        doctor = serializer.save()
        return Response(
            DoctorSerializer(doctor, context={'request': request, 'include_private': True}).data,
            status=status.HTTP_201_CREATED,
        )


class DoctorDetailView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == 'GET' else [IsAuthenticated()]

    def _get(self, request, pk):
        return get_object_or_404(doctor_queryset(request.user, {}), pk=pk)

    def get(self, request, pk):
        doctor = self._get(request, pk)
        return Response(DoctorSerializer(doctor, context=private_context(request, doctor)).data)

    def patch(self, request, pk):
        doctor = self._get(request, pk)
        user = request.user
        if user.role == User.Role.ADMIN:
            serializer = DoctorWriteSerializer(
                doctor, data=request.data, partial=True, context={'request': request}
            )
        elif user.role == User.Role.DOCTOR and user.pk == doctor.pk:
            serializer = DoctorSelfUpdateSerializer(doctor, data=request.data, partial=True)
        else:
            raise PermissionDenied()
        serializer.is_valid(raise_exception=True)
        doctor = serializer.save()
        doctor = self._get(request, doctor.pk)
        return Response(DoctorSerializer(doctor, context={'request': request, 'include_private': True}).data)

    put = patch

    def delete(self, request, pk):
        if request.user.role != User.Role.ADMIN:
            raise PermissionDenied()
        doctor = self._get(request, pk)
        services.soft_delete_user(doctor.user, acting_user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
