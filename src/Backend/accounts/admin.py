from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import DoctorProfile, PatientProfile, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'status', 'is_active')
    list_filter = ('role', 'status', 'is_active')

    fieldsets = UserAdmin.fieldsets + (
        ('Additional Information', {
            'fields': ('phone_number', 'role', 'status', 'national_id',
                       'job_title', 'department', 'work_location', 'deleted_at')
        }),
    )


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'gender', 'date_of_birth', 'blood_type')
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'specialty', 'consultation_fee', 'approval_status',
                    'is_accepting_appointments')
    list_filter = ('specialty', 'approval_status')
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')
