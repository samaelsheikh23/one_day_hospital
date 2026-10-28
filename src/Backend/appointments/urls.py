from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register('appointments', views.AppointmentViewSet, basename='appointment')

urlpatterns = [
    path('payments/', views.PaymentListView.as_view(), name='payment-list'),
    path('payments/summary/', views.PaymentSummaryView.as_view(), name='payment-summary'),
    path('payments/export/', views.PaymentExportView.as_view(), name='payment-export'),
    path('medical-record/', views.MedicalRecordView.as_view(), name='medical-record'),
] + router.urls
