from django.urls import path

from . import views

urlpatterns = [
    path('public/', views.PublicSettingsView.as_view(), name='settings-public'),
    path('role-permissions/', views.RolePermissionsView.as_view(), name='role-permissions'),
    path('', views.SystemSettingsView.as_view(), name='settings'),
]
