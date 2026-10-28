from django.contrib import admin

from .models import BlockedSlot, DoctorSchedule, ScheduleOverride

admin.site.register([DoctorSchedule, ScheduleOverride, BlockedSlot])
