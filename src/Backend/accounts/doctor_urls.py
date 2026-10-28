from django.urls import path

from . import doctor_views

# Mounted under /api/doctors/ (schedule/slot routes are added by schedules.urls)
urlpatterns = [
    path('', doctor_views.DoctorListCreateView.as_view(), name='doctor-list'),
    path('<int:pk>/', doctor_views.DoctorDetailView.as_view(), name='doctor-detail'),
]
