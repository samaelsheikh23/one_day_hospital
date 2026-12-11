from rest_framework import generics
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import DoctorProfile
from core.permissions import IsAdmin, IsDoctor
from schedules import services
from schedules.models import ScheduleOverride
from schedules.serializers import ScheduleOverrideSerializer, WeeklyScheduleReadSerializer, WeeklyScheduleSerializer


def _doctor_or_404(pk) -> DoctorProfile:
    try:
        return DoctorProfile.objects.get(pk=pk)
    except DoctorProfile.DoesNotExist:
        raise NotFound("No doctor profile exists for this user.", code="DOCTOR_NOT_FOUND") from None


class BaseScheduleView(APIView):
    """GET / PUT a weekly schedule. Subclasses decide which doctor, and who may do it."""

    def get_doctor(self, request) -> DoctorProfile:
        raise NotImplementedError

    def get(self, request):
        return Response(WeeklyScheduleReadSerializer(self.get_doctor(request)).data)

    def put(self, request):
        serializer = WeeklyScheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doctor = self.get_doctor(request)
        services.replace_weekly_schedule(doctor, **serializer.validated_data)
        return Response(WeeklyScheduleReadSerializer(doctor).data)


class MyScheduleView(BaseScheduleView):
    """Doctor: own weekly working hours."""
    permission_classes = [IsDoctor]

    def get_doctor(self, request):
        return _doctor_or_404(request.user.pk)


class AdminDoctorScheduleView(BaseScheduleView):
    """Admin: any doctor's weekly working hours."""
    permission_classes = [IsAdmin]

    def get_doctor(self, request):
        return _doctor_or_404(self.kwargs["doctor_id"])


class MyScheduleOverridesView(generics.ListCreateAPIView):
    """Doctor: days off and custom hours for specific dates."""
    serializer_class = ScheduleOverrideSerializer
    permission_classes = [IsDoctor]

    def get_queryset(self):
        return ScheduleOverride.objects.filter(doctor_id=self.request.user.pk).order_by("date")

    def perform_create(self, serializer):
        doctor = _doctor_or_404(self.request.user.pk)
        override = services.add_override(doctor, **serializer.validated_data)
        serializer.instance = override


class MyScheduleOverrideDetailView(generics.DestroyAPIView):
    """DELETE /api/doctors/me/schedule/overrides/{id}/"""
    permission_classes = [IsDoctor]

    def get_object(self):
        override = ScheduleOverride.objects.filter(pk=self.kwargs["pk"], doctor_id=self.request.user.pk).first()
        if override is None:
            raise NotFound("No such override.", code="OVERRIDE_NOT_FOUND")
        return override

    def perform_destroy(self, instance):
        services.remove_override(_doctor_or_404(self.request.user.pk), instance.pk)
