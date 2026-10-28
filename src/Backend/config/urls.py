from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.views import LoginView

urlpatterns = [
    path('admin/', admin.site.urls),

    path('api/accounts/', include('accounts.urls')),
    path('api/doctors/', include('accounts.doctor_urls')),
    path('api/doctors/', include('schedules.urls')),
    path('api/specialties/', include('specialties.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/settings/', include('core.urls')),
    path('api/', include('appointments.urls')),
    path('api/', include('reports.urls')),

    # Login (email + password) and token refresh
    path('api/token/', LoginView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]
