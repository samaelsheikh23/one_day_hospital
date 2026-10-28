from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import DoctorProfile, PatientProfile, User
from .services import profile_is_complete


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "role", "is_active")
    list_filter = ("role", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Additional Information", {"fields": ("phone_number", "role")}),)


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "date_of_birth", "phone")
    search_fields = ("user__username", "user__email", "user__phone_number", "user__first_name", "user__last_name")

    @admin.display(description="Phone")
    def phone(self, profile):
        return profile.user.phone_number


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "specialty", "approval_status", "is_accepting_appointments")
    list_filter = ("approval_status", "specialty")
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name")
    actions = ("approve", "reject")

    @admin.action(description="Approve selected doctors")
    def approve(self, request, queryset):
        incomplete = [p.user.username for p in queryset if not profile_is_complete(p.user)]
        if incomplete:
            self.message_user(request, f"Profile incomplete, cannot approve: {', '.join(incomplete)}", level="ERROR")
            return
        queryset.update(approval_status=DoctorProfile.ApprovalStatus.APPROVED, is_accepting_appointments=True)

    @admin.action(description="Reject selected doctors")
    def reject(self, request, queryset):
        queryset.update(approval_status=DoctorProfile.ApprovalStatus.REJECTED, is_accepting_appointments=False)
