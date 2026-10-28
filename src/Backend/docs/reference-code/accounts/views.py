from django.db.models import ProtectedError
from rest_framework import generics, serializers, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts.models import DoctorProfile, PatientProfile, User
from accounts.serializers import (
    PROFILE_ACCESSORS,
    PROFILE_MODELS,
    PROFILE_SERIALIZERS,
    AdminUserSerializer,
    DoctorProfileSerializer,
    LoginSerializer,
    MeSerializer,
    ReceptionPatientSerializer,
    RegisterSerializer,
)
from accounts.services import profile_is_complete
from core.exceptions import Conflict, Unprocessable
from core.permissions import IsAdmin, IsStaff


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class LoginView(TokenObtainPairView):
    """POST username + password -> {access, refresh}."""
    serializer_class = LoginSerializer


class MeView(APIView):
    """Who am I, my role profile, and whether the profile still needs completing."""

    def get(self, request):
        user = User.objects.select_related(*PROFILE_ACCESSORS.values()).get(pk=request.user.pk)
        return Response(MeSerializer(user).data)


def _profile_serializer(user):
    if user.role not in PROFILE_SERIALIZERS:
        raise PermissionDenied("Your role has no profile form.")
    return PROFILE_SERIALIZERS[user.role]


class MyProfileView(APIView):
    """GET, or PUT to create / replace, the caller's role-specific profile."""

    def get(self, request):
        profile = getattr(request.user, PROFILE_ACCESSORS[request.user.role], None)
        if profile is None:
            raise NotFound("Profile not completed yet.")
        return Response(_profile_serializer(request.user)(profile).data)

    def put(self, request):
        serializer = _profile_serializer(request.user)(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile, _ = PROFILE_MODELS[request.user.role].objects.update_or_create(
            user=request.user, defaults=serializer.validated_data
        )
        return Response(_profile_serializer(request.user)(profile).data)


class ReceptionPatientView(generics.ListCreateAPIView):
    """Front desk: find a patient (?search=) or register a walk-in / phone caller."""

    serializer_class = ReceptionPatientSerializer
    permission_classes = [IsStaff]

    def get_queryset(self):
        queryset = PatientProfile.objects.select_related("user").order_by("user_id")
        if search := self.request.query_params.get("search"):
            by_email = queryset.filter(user__username__icontains=search)  # username == email for front-desk patients
            by_phone = queryset.filter(user__phone_number__icontains=search)
            queryset = (by_email | by_phone).distinct()
        return queryset


class AdminUserViewSet(viewsets.ModelViewSet):
    """Admin-only CRUD over every user.

    Prefer deactivation (is_active=false) over deletion: a user who has
    appointments or payments cannot be deleted (the database blocks it).
    """

    serializer_class = AdminUserSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        queryset = User.objects.order_by("id")
        for param in ("role", "is_active"):
            if value := self.request.query_params.get(param):
                queryset = queryset.filter(**{param: value})
        return queryset

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            raise Conflict("This user has appointments or payments. Deactivate the account instead.", code="USER_HAS_RECORDS")


class AdminDoctorListView(generics.ListAPIView):
    """Admin: every doctor profile, including pending and rejected ones (the approval work-list)."""

    queryset = DoctorProfile.objects.select_related("user", "specialty").order_by("user_id")
    serializer_class = DoctorProfileSerializer
    permission_classes = [IsAdmin]


class DoctorApprovalSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approve", "reject"])


class DoctorApprovalView(APIView):
    """Admin gate: a self-registered doctor becomes visible and bookable only once approved."""

    permission_classes = [IsAdmin]

    def post(self, request, pk):
        serializer = DoctorApprovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            profile = DoctorProfile.objects.select_related("user").get(pk=pk)
        except DoctorProfile.DoesNotExist:
            raise NotFound("No doctor profile exists with this id.")

        if serializer.validated_data["decision"] == "approve":
            if not profile_is_complete(profile.user):
                raise Unprocessable(
                    "The profile is incomplete: a license number, a bio and at least one weekly working window are required.",
                    code="DOCTOR_PROFILE_INCOMPLETE",
                )
            profile.approval_status = DoctorProfile.ApprovalStatus.APPROVED
            profile.is_accepting_appointments = True
        else:
            profile.approval_status = DoctorProfile.ApprovalStatus.REJECTED
            profile.is_accepting_appointments = False
        profile.save(update_fields=["approval_status", "is_accepting_appointments", "updated_at"])
        return Response(DoctorProfileSerializer(profile).data)
