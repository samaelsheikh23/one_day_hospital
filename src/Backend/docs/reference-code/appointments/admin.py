from django.contrib import admin

from appointments import services
from core.exceptions import DomainError
from .models import Appointment, AppointmentHistory, Payment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    """Status changes go through the same services as the API (buttons below), never by editing the field."""

    list_display = ("id", "patient_name", "doctor_name", "start_at", "status", "channel")
    list_filter = ("status", "channel", "doctor__specialty")
    search_fields = ("patient__user__username", "patient__user__first_name", "patient__user__last_name", "doctor__user__username")
    date_hierarchy = "start_at"
    readonly_fields = [field.name for field in Appointment._meta.fields]
    actions = ("confirm", "complete", "cancel")

    @admin.display(description="Patient")
    def patient_name(self, appointment):
        return appointment.patient.user.display_name

    @admin.display(description="Doctor")
    def doctor_name(self, appointment):
        return appointment.doctor.user.display_name

    def _run(self, request, queryset, service):
        for appointment in queryset:
            try:
                service(actor=request.user, appointment_id=appointment.pk)
            except DomainError as exc:
                self.message_user(request, f"#{appointment.pk}: {exc.message}", level="WARNING")

    @admin.action(description="Confirm selected (records payment of the consultation fee)")
    def confirm(self, request, queryset):
        self._run(request, queryset, services.confirm_appointment)

    @admin.action(description="Mark selected as completed")
    def complete(self, request, queryset):
        self._run(request, queryset, services.complete_appointment)

    @admin.action(description="Cancel selected (clinic request)")
    def cancel(self, request, queryset):
        self._run(request, queryset, services.cancel_appointment)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("appointment", "amount", "method", "status", "received_by", "paid_at")
    list_filter = ("method", "status")
    readonly_fields = [field.name for field in Payment._meta.fields]

    def has_add_permission(self, request):
        return False  # payments are created by confirming an appointment


@admin.register(AppointmentHistory)
class AppointmentHistoryAdmin(admin.ModelAdmin):
    list_display = ("appointment", "action", "from_status", "to_status", "changed_by", "created_at")
    list_filter = ("action",)
    readonly_fields = [field.name for field in AppointmentHistory._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
