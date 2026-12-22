from django.urls import path

from . import views

urlpatterns = [
    path('login/', views.LoginView.as_view(), name='login'),
    path('email-otp/request/', views.EmailOTPRequestView.as_view(), name='email-otp-request'),
    path('email-otp/verify/', views.EmailOTPVerifyView.as_view(), name='email-otp-verify'),
    path('login-otp/request/', views.PhoneOTPRequestView.as_view(), name='login-otp-request'),
    path('login-otp/status/', views.PhoneOTPStatusView.as_view(), name='login-otp-status'),
    path('login-otp/verify/', views.PhoneOTPVerifyView.as_view(), name='login-otp-verify'),
    path('oauth/google/', views.GoogleOAuthView.as_view(), name='oauth-google'),
    path('oauth/apple/', views.AppleOAuthView.as_view(), name='oauth-apple'),
    path('register/', views.PatientRegisterView.as_view(), name='patient-register'),
    path('me/', views.CurrentUserView.as_view(), name='current-user'),
    path('change-password/', views.ChangePasswordView.as_view(), name='change-password'),
    path('password-reset/request/', views.PasswordResetRequestView.as_view(), name='password-reset-request'),
    path('password-reset/verify/', views.PasswordResetVerifyView.as_view(), name='password-reset-verify'),
    path('password-reset/confirm/', views.PasswordResetConfirmView.as_view(), name='password-reset-confirm'),

    path('users/', views.UserListCreateView.as_view(), name='user-list'),
    path('users/export/', views.UserExportView.as_view(), name='user-export'),
    path('users/bulk/', views.UserBulkView.as_view(), name='user-bulk'),
    path('users/<int:pk>/', views.UserDetailView.as_view(), name='user-detail'),
    path('users/<int:pk>/reset-password/', views.UserResetPasswordView.as_view(), name='user-reset-password'),

    path('patients/', views.PatientListCreateView.as_view(), name='patient-list'),
    path('patients/summary/', views.PatientSummaryView.as_view(), name='patient-summary'),
    path('patients/<int:pk>/', views.PatientDetailView.as_view(), name='patient-detail'),
]
