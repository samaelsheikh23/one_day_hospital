from django.urls import path

from . import views

# Mounted under /api/doctors/
urlpatterns = [
    path('schedules/overview/', views.ScheduleOverviewView.as_view(), name='schedule-overview'),
    path('<int:pk>/schedule/', views.WeeklyScheduleView.as_view(), name='doctor-schedule'),
    path('<int:pk>/overrides/', views.OverrideListView.as_view(), name='doctor-overrides'),
    path(
        '<int:pk>/overrides/<int:override_id>/',
        views.OverrideDetailView.as_view(),
        name='doctor-override-detail',
    ),
    path('<int:pk>/slots/', views.SlotListView.as_view(), name='doctor-slots'),
    path('<int:pk>/blocked-slots/', views.BlockedSlotView.as_view(), name='doctor-blocked-slots'),
    path(
        '<int:pk>/blocked-slots/<int:slot_id>/',
        views.BlockedSlotDetailView.as_view(),
        name='doctor-blocked-slot-detail',
    ),
]
