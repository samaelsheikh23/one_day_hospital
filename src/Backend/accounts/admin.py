from django.conf import settings
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import DoctorProfile, PatientProfile, SocialAccount, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'status', 'is_active')
    list_filter = ('role', 'status', 'is_active')

    fieldsets = UserAdmin.fieldsets + (
        (
            'Additional Information',
            {
                'fields': (('plain_password',) if settings.LOCAL_DEMO_PASSWORDS else ())
                + (
                    'phone_number',
                    'role',
                    'status',
                    'national_id',
                    'job_title',
                    'department',
                    'work_location',
                    'preferences',
                    'profile_photo',
                    'deleted_at',
                )
            },
        ),
    )

    def save_model(self, request, obj, form, change):
        if settings.LOCAL_DEMO_PASSWORDS and 'plain_password' in getattr(form, 'changed_data', ()):
            if obj.plain_password:
                obj.set_password(obj.plain_password)
            else:
                obj.set_unusable_password()
        super().save_model(request, obj, form, change)


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'gender', 'date_of_birth', 'blood_type')
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'specialty', 'consultation_fee', 'approval_status', 'is_accepting_appointments')
    list_filter = ('specialty', 'approval_status')
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')


@admin.register(SocialAccount)
class SocialAccountAdmin(admin.ModelAdmin):
    list_display = ('user', 'provider', 'email', 'provider_user_id', 'created_at')
    list_filter = ('provider',)
    search_fields = ('user__email', 'email', 'provider_user_id')
