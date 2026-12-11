from django.urls import path

from . import views

urlpatterns = [
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    path('reports/<str:kind>/', views.ReportView.as_view(), name='report'),
    path('reports/<str:kind>/export/', views.ReportExportView.as_view(), name='report-export'),
]
