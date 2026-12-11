from datetime import date, datetime, time, timedelta

from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.mixins import CreateModelMixin, ListModelMixin, RetrieveModelMixin
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ReadOnlyModelViewSet

from accounts.models import DoctorProfile, User
from appointments import services
from appointments.availability import get_booking_policy, list_day_slots
from appointments.models import Appointment, AppointmentHistory
from appointments.serializers import (
    AppointmentHistorySerializer,
    AppointmentSerializer,
    BookAppointmentSerializer,
    CancelSerializer,
    ConfirmSerializer,
    DoctorListSerializer,
    RescheduleSerializer,
    SlotSerializer,
)
from core.permissions import IsStaff

# ?param= -> model field, and the allowed values (None = an integer id)
LIST_FILTERS = (
    ("status", "status", Appointment.Status.values),
    ("doctor", "doctor_id", None),
    ("patient", "patient_id", None),
    ("specialty", "doctor__specialty_id", None),
)


def _parse_day(raw):
    try:
        return date.fromisoformat(raw) if raw else None
    except (TypeError, ValueError):
        raise ValidationError({"date": "Must be a date in YYYY-MM-DD format."}) from None


def _parse_id(raw, param):
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise ValidationError({param: "Must be an id."}) from None


def _apply_filters(queryset, params):
    if day := _parse_day(params.get("date")):
        day_start = datetime.combine(day, time.min, tzinfo=get_booking_policy().clinic_tz)
        queryset = queryset.filter(start_at__gte=day_start, start_at__lt=day_start + timedelta(days=1))
    for param, field, choices in LIST_FILTERS:
        if not (value := params.get(param)):
            continue
        if choices is not None:
            if value not in choices:
                raise ValidationError({param: f"Must be one of: {', '.join(choices)}."})
        else:
            value = _parse_id(value, param)
        queryset = queryset.filter(**{field: value})
    return queryset


class AppointmentViewSet(CreateModelMixin, ListModelMixin, RetrieveModelMixin, GenericViewSet):
    """One resource, scoped by role:

    * patients and doctors only ever see their own appointments (list / detail / actions);
    * receptionists and admins see and manage everything;
    * the status can only change through the actions below, i.e. through the state machine in services.py.
    """

    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        return {
            "create": BookAppointmentSerializer,
            "reschedule": RescheduleSerializer,
            "confirm": ConfirmSerializer,
            "cancel": CancelSerializer,
            "history": AppointmentHistorySerializer,
        }.get(self.action, AppointmentSerializer)

    def get_queryset(self):
        user = self.request.user
        queryset = Appointment.objects.select_related("doctor__user", "doctor__specialty", "patient__user", "payment")
        if user.role == User.Role.PATIENT:
            queryset = queryset.filter(patient_id=user.pk)
        elif user.role == User.Role.DOCTOR:
            queryset = queryset.filter(doctor_id=user.pk)
        return _apply_filters(queryset, self.request.query_params)

    def _data(self, appointment):
        return AppointmentSerializer(appointment, context=self.get_serializer_context()).data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = services.book_appointment(actor=request.user, **serializer.validated_data)
        return Response(self._data(appointment), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        self.get_object()  # 404 when the caller may not see this appointment
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = services.reschedule_appointment(
            actor=request.user, appointment_id=pk, new_start_at=serializer.validated_data["new_start_at"]
        )
        return Response(self._data(appointment))

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = services.cancel_appointment(
            actor=request.user, appointment_id=pk, reason_code=serializer.validated_data.get("reason")
        )
        return Response(self._data(appointment))

    @action(detail=True, methods=["post"], permission_classes=[IsStaff])
    def confirm(self, request, pk=None):
        """Front desk: patient has arrived, offline payment taken -> PENDING becomes CONFIRMED."""
        self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = services.confirm_appointment(actor=request.user, appointment_id=pk, **serializer.validated_data)
        return Response(self._data(appointment))

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        self.get_object()
        appointment = services.complete_appointment(actor=request.user, appointment_id=pk)
        return Response(self._data(appointment))

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        self.get_object()
        history = AppointmentHistory.objects.filter(appointment_id=pk)  # ordered by Meta.ordering
        return Response(AppointmentHistorySerializer(history, many=True).data)


class DoctorCatalogViewSet(ReadOnlyModelViewSet):
    """Approved doctors that are open for booking: the patient's 'browse doctors' list."""

    serializer_class = DoctorListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = DoctorProfile.objects.filter(
            approval_status=DoctorProfile.ApprovalStatus.APPROVED,
            is_accepting_appointments=True,
            user__is_active=True,
        ).select_related("user", "specialty")
        if raw := self.request.query_params.get("specialty"):
            queryset = queryset.filter(specialty_id=_parse_id(raw, "specialty"))
        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if day := _parse_day(self.request.query_params.get("date")):
            context["day"] = day
        return context

    @action(detail=True, methods=["get"])
    def availability(self, request, pk=None):
        """GET /api/doctors/{id}/availability/?date=YYYY-MM-DD -> every slot of that day with its status."""
        doctor = self.get_object()
        day = _parse_day(request.query_params.get("date"))
        if day is None:
            raise ValidationError({"date": "This field is required."})
        slots = list_day_slots(doctor, day)
        return Response({"date": day, "slot_duration_minutes": doctor.slot_duration_minutes, "slots": SlotSerializer(slots, many=True).data})
