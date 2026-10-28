from django.contrib import admin

from .models import Appointment, AppointmentHistory, Payment, VisitRecord

admin.site.register([Appointment, AppointmentHistory, Payment, VisitRecord])
