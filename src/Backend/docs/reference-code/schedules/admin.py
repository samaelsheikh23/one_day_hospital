from django.contrib import admin

from .models import DoctorSchedule, ScheduleOverride


@admin.register(DoctorSchedule)
class DoctorScheduleAdmin(admin.ModelAdmin):
    list_display = ("doctor", "weekday", "start_time", "end_time", "is_active")
    list_filter = ("weekday", "is_active")
    search_fields = ("doctor__user__username", "doctor__user__first_name", "doctor__user__last_name")


@admin.register(ScheduleOverride)
class ScheduleOverrideAdmin(admin.ModelAdmin):
    list_display = ("doctor", "date", "kind", "start_time", "end_time", "reason")
    list_filter = ("kind",)
    search_fields = ("doctor__user__username", "doctor__user__first_name", "doctor__user__last_name")
