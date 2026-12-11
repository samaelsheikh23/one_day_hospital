from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView

from accounts.views import AdminDoctorListView, AdminUserViewSet, DoctorApprovalView, LoginView, ReceptionPatientView
from appointments.views import AppointmentViewSet, DoctorCatalogViewSet
from core.views import SettingsView
from schedules.views import (
    AdminDoctorScheduleView,
    MyScheduleOverrideDetailView,
    MyScheduleOverridesView,
    MyScheduleView,
)
from specialties.views import SpecialtyViewSet

router = DefaultRouter()
router.register("appointments", AppointmentViewSet, basename="appointments")
router.register("doctors", DoctorCatalogViewSet, basename="doctors")
router.register("specialties", SpecialtyViewSet, basename="specialties")
router.register("admin/users", AdminUserViewSet, basename="admin-users")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/accounts/", include("accounts.urls")),
    path("api/token/", LoginView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/token/blacklist/", TokenBlacklistView.as_view(), name="token_blacklist"),  # logout
    path("api/", include(router.urls)),
    path("api/doctors/me/schedule/", MyScheduleView.as_view(), name="my-schedule"),
    path("api/doctors/me/schedule/overrides/", MyScheduleOverridesView.as_view(), name="my-schedule-overrides"),
    path("api/doctors/me/schedule/overrides/<int:pk>/", MyScheduleOverrideDetailView.as_view(), name="my-schedule-override"),
    path("api/reception/patients/", ReceptionPatientView.as_view(), name="reception-patients"),
    path("api/admin/doctors/", AdminDoctorListView.as_view(), name="admin-doctors"),
    path("api/admin/doctors/<int:pk>/approval/", DoctorApprovalView.as_view(), name="doctor-approval"),
    path("api/admin/doctors/<int:doctor_id>/schedule/", AdminDoctorScheduleView.as_view(), name="admin-doctor-schedule"),
    path("api/admin/settings/", SettingsView.as_view(), name="admin-settings"),
]
