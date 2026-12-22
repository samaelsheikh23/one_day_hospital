import logging

from django.conf import settings as dj_settings
from django.db import transaction
from django.db.models import Count, Max, Q, Value
from django.db.models.functions import Concat
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from appointments.models import Appointment
from core.exceptions import Conflict
from core.pagination import StandardPagination
from core.utils import csv_response, date_range_bounds, day_bounds, local_today, month_range
from notifications import services as notifications
from notifications.models import Notification

from . import oauth, services, sms
from .models import SocialAccount, User
from .permissions import IsAdmin, IsStaffOrDoctor, IsStaffRole, is_staff_role
from .serializers import (
    AppleOAuthSerializer,
    BulkActionSerializer,
    ChangePasswordSerializer,
    EmailOTPRequestSerializer,
    EmailOTPVerifySerializer,
    EmailSerializer,
    EmailTokenObtainPairSerializer,
    GoogleOAuthSerializer,
    MeSerializer,
    MeUpdateSerializer,
    PatientListSerializer,
    PatientProfileSerializer,
    PatientRegisterSerializer,
    PatientWriteSerializer,
    PhoneOTPRequestSerializer,
    PhoneOTPVerifySerializer,
    ResetPasswordSerializer,
    UserListSerializer,
    UserWriteSerializer,
    VerifyCodeSerializer,
)

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------
# authentication
# --------------------------------------------------------------------------


class LoginView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer


class PatientRegisterView(generics.CreateAPIView):
    serializer_class = PatientRegisterSerializer
    permission_classes = [AllowAny]


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(MeSerializer(request.user).data)

    @transaction.atomic
    def patch(self, request):
        # Merge preference and profile changes against the latest committed row.
        request.user.refresh_from_db(from_queryset=User.objects.select_for_update())
        serializer = MeUpdateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        request.user.refresh_from_db()
        return Response(MeSerializer(request.user).data)

    put = patch


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save()
        return Response({'detail': 'Password changed successfully.'})


class PasswordResetRequestView(APIView):
    """Return the same success message for existing and unknown accounts."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not dj_settings.TESTING and not services.otp_mail_available():
            logger.warning('Password reset requested while Email SMTP is not configured in src/Backend/.env.')
            return Response(
                {
                    'detail': (
                        'Email verification service is currently unavailable. '
                        'Please try again later or contact hospital support.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = User.objects.filter(
            email__iexact=serializer.validated_data['email'], deleted_at__isnull=True
        ).first()
        if user:
            try:
                services.send_reset_code(user)
            except ValidationError:
                raise
            except Exception:
                logger.exception('Failed to send password reset email')
                return Response(
                    {
                        'detail': (
                            'We could not send the verification email right now. '
                            'Please verify your email address and try again in a few minutes.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return Response({'detail': 'If the email exists, a verification code was sent.'})


class PasswordResetVerifyView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.verify_reset_code(**serializer.validated_data)
        return Response({'detail': 'Code verified.'})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        services.reset_password_with_code(d['email'], d['code'], d['new_password'])
        return Response({'detail': 'Your password has been changed.'})


class EmailOTPRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = EmailOTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.send_email_otp(**serializer.validated_data)
        return Response(
            {
                'channel': 'email',
                'detail': 'If the account exists, a sign-in code was sent.',
                'expires_in_minutes': dj_settings.PASSWORD_RESET_CODE_TTL_MINUTES,
            }
        )


class EmailOTPVerifyView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = EmailOTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.verify_email_otp(**serializer.validated_data)
        return _oauth_token_response(user, False)


class PhoneOTPRequestView(APIView):
    """Generate and deliver a real 6-digit OTP via SMS to a registered user's phone."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PhoneOTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        sender = sms.MessageSender(sms.GatewayFactory.create())
        try:
            user, _ = services.send_phone_otp(
                d['phone_number'],
                portal=d.get('portal') or None,
                sender=sender,
            )
        except sms.SMSDeliveryError as exc:
            logger.warning('Phone OTP delivery failed via %s', sender.gateway.name)
            return Response({'detail': exc.user_message}, status=status.HTTP_400_BAD_REQUEST)
        channel = sender.gateway.channel
        detail = (
            'Verification OTP sent to your WhatsApp.'
            if channel == 'whatsapp'
            else 'Verification OTP sent via SMS to your phone number.'
        )
        return Response(
            {
                'detail': detail,
                'channel': channel,
                'masked_phone': services.mask_phone(user.phone_number),
                'expires_in_minutes': dj_settings.PASSWORD_RESET_CODE_TTL_MINUTES,
            }
        )


class PhoneOTPVerifyView(APIView):
    """Verify the 6-digit OTP against PostgreSQL and return JWT tokens + user."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PhoneOTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        user = services.verify_phone_otp(
            d['phone_number'],
            d['code'],
            portal=d.get('portal') or None,
        )
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': MeSerializer(user).data,
            }
        )


def _oauth_token_response(user, is_new_user):
    refresh = RefreshToken.for_user(user)
    needs_profile = user.role == User.Role.PATIENT and (not user.phone_number or not user.national_id)
    return Response(
        {
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': MeSerializer(user).data,
            'is_new_user': is_new_user,
            'needs_profile_completion': needs_profile,
        }
    )


class GoogleOAuthView(APIView):
    """Verify a Google OAuth token/code with Google servers and issue JWT tokens."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = GoogleOAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        try:
            identity = oauth.verify_google_credentials(
                id_token=(d.get('id_token') or '').strip(),
                access_token=(d.get('access_token') or '').strip(),
                code=(d.get('code') or '').strip(),
                redirect_uri=(d.get('redirect_uri') or '').strip(),
            )
        except oauth.OAuthError as exc:
            logger.warning('Google OAuth failed: %s', exc)
            return Response({'detail': exc.user_message}, status=status.HTTP_400_BAD_REQUEST)

        user, is_new_user = services.authenticate_social_user(
            provider=SocialAccount.Provider.GOOGLE,
            provider_user_id=identity['sub'],
            email=identity['email'],
            full_name=identity['full_name'],
            portal=d.get('portal') or None,
        )
        return _oauth_token_response(user, is_new_user)


class AppleOAuthView(APIView):
    """Verify a Sign in with Apple identity token against Apple JWKS and issue JWT tokens."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = AppleOAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        try:
            identity = oauth.verify_apple_credentials(
                id_token=d['id_token'].strip(),
                full_name=(d.get('full_name') or '').strip(),
            )
        except oauth.OAuthError as exc:
            logger.warning('Apple OAuth failed: %s', exc)
            return Response({'detail': exc.user_message}, status=status.HTTP_400_BAD_REQUEST)

        user, is_new_user = services.authenticate_social_user(
            provider=SocialAccount.Provider.APPLE,
            provider_user_id=identity['sub'],
            email=identity['email'],
            full_name=identity['full_name'],
            portal=d.get('portal') or None,
        )
        return _oauth_token_response(user, is_new_user)


# --------------------------------------------------------------------------
# user administration (admin)
# --------------------------------------------------------------------------


def _user_id_filter(q):
    """Match 'REC-0024', 'DOC-0012', 'ADM-0001' or a plain/zero-padded patient number."""
    import re

    m = re.fullmatch(r'(?:REC|DOC|ADM)-(\d+)|#?(\d{1,9})', q.strip(), re.IGNORECASE)
    if not m:
        return Q()
    return Q(pk=int(m.group(1) or m.group(2)))


def filter_users(qs, params):
    qs = qs.filter(deleted_at__isnull=True)
    if params.get('role'):
        qs = qs.filter(role=params['role'])
    if params.get('status'):
        qs = qs.filter(status=params['status'])
    q = (params.get('q') or params.get('search') or '').strip()
    if q:
        qs = qs.annotate(_name=Concat('first_name', Value(' '), 'last_name')).filter(
            Q(_name__icontains=q)
            | Q(username__icontains=q)
            | Q(email__icontains=q)
            | Q(phone_number__icontains=q)
            | _user_id_filter(q)
        )
    return qs


class UserListCreateView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        qs = filter_users(User.objects.select_related('patient_profile'), request.query_params).order_by(
            '-date_joined', '-pk'
        )
        # role tabs ignore the role filter itself
        base = filter_users(
            User.objects.all(), {k: v for k, v in request.query_params.items() if k != 'role'}
        )
        by_role = dict(base.order_by().values_list('role').annotate(n=Count('pk')))
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        response = paginator.get_paginated_response(UserListSerializer(page, many=True).data)
        response.data['counts'] = {
            'all': sum(by_role.values()),
            **{r.value: by_role.get(r.value, 0) for r in User.Role},
        }
        return response

    def post(self, request):
        serializer = UserWriteSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        notifications.notify(
            notifications.staff_recipients(),
            Notification.Kind.SYSTEM,
            f'New {user.role} account created',
            f'{user.display_name} was added by {request.user.display_name}.',
        )
        data = MeSerializer(user).data
        data['invitation_email_sent'] = getattr(user, '_invite_email_sent', True)
        return Response(data, status=status.HTTP_201_CREATED)


class UserDetailView(APIView):
    permission_classes = [IsAdmin]

    def _get(self, pk):
        return get_object_or_404(User, pk=pk, deleted_at__isnull=True)

    def get(self, request, pk):
        return Response(MeSerializer(self._get(pk)).data)

    def patch(self, request, pk):
        user = self._get(pk)
        serializer = UserWriteSerializer(user, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(MeSerializer(user).data)

    put = patch

    def delete(self, request, pk):
        services.soft_delete_user(self._get(pk), acting_user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserResetPasswordView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk, deleted_at__isnull=True)
        services.send_reset_code(user)
        return Response({'detail': 'A secure reset code was sent to the user.'})


class UserBulkView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request):
        serializer = BulkActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ids, action = serializer.validated_data['ids'], serializer.validated_data['action']
        results = {'done': [], 'failed': []}
        for user in User.objects.filter(pk__in=ids, deleted_at__isnull=True):
            try:
                if action == 'delete':
                    services.soft_delete_user(user, acting_user=request.user)
                else:
                    new_status = User.Status.ACTIVE if action == 'activate' else User.Status.INACTIVE
                    services.ensure_admin_remains(user, new_status=new_status)
                    user.status = new_status
                    user.save()
                results['done'].append(user.pk)
            except Conflict as exc:
                results['failed'].append({'id': user.pk, 'reason': str(exc.detail)})
        return Response(results)


class UserExportView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        qs = filter_users(User.objects.all(), request.query_params).order_by('pk')
        rows = [
            [
                u.display_id,
                u.display_name,
                u.email,
                u.phone_number or '',
                u.role,
                u.status,
                timezone.localtime(u.date_joined).strftime('%Y-%m-%d'),
            ]
            for u in qs
        ]
        return csv_response('users.csv', ['ID', 'Name', 'Email', 'Phone', 'Role', 'Status', 'Joined'], rows)


# --------------------------------------------------------------------------
# patients (reception, admin; doctors see only patients they have treated)
# --------------------------------------------------------------------------


def patient_queryset(user):
    qs = User.objects.filter(role=User.Role.PATIENT, deleted_at__isnull=True).select_related(
        'patient_profile'
    )
    if user.role == User.Role.DOCTOR:
        qs = qs.filter(patient_profile__appointments__doctor_id=user.pk).distinct()
    return qs.annotate(
        total_visits=Count('patient_profile__appointments', distinct=True),
        last_appointment=Max('patient_profile__appointments__start_at'),
    )


class PatientListCreateView(APIView):
    permission_classes = [IsStaffOrDoctor]

    def get(self, request):
        qs = filter_users(
            patient_queryset(request.user),
            {'q': request.query_params.get('q') or request.query_params.get('search')},
        )
        qs = qs.order_by('-date_joined', '-pk')
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(PatientListSerializer(page, many=True).data)

    def post(self, request):
        if not is_staff_role(request.user):
            self.permission_denied(request)
        serializer = PatientWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                'id': user.pk,
                'patient_id': user.display_id,
                'full_name': user.display_name,
                'invitation_email_sent': getattr(user, '_invite_email_sent', True),
            },
            status=status.HTTP_201_CREATED,
        )


class PatientSummaryView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        patients = User.objects.filter(role=User.Role.PATIENT, deleted_at__isnull=True)
        first, last = month_range()
        start, end = date_range_bounds(first, last)
        t_start, t_end = day_bounds(local_today())
        return Response(
            {
                'registered_patients': patients.count(),
                'new_this_month': patients.filter(date_joined__gte=start, date_joined__lt=end).count(),
                'with_appointments_today': Appointment.objects.filter(
                    start_at__gte=t_start,
                    start_at__lt=t_end,
                )
                .values('patient')
                .distinct()
                .count(),
            }
        )


class PatientDetailView(APIView):
    permission_classes = [IsStaffOrDoctor]

    def _get(self, request, pk):
        return get_object_or_404(patient_queryset(request.user), pk=pk)

    def get(self, request, pk):
        user = self._get(request, pk)
        medical = request.user.role in (User.Role.ADMIN, User.Role.DOCTOR)
        history = (
            Appointment.objects.filter(patient_id=user.pk)
            .select_related('doctor__user', 'doctor__specialty', 'payment')
            .order_by('-start_at')
        )
        if request.user.role == User.Role.DOCTOR:
            history = history.filter(doctor_id=request.user.pk)
        from appointments.serializers import AppointmentListSerializer

        return Response(
            {
                'id': user.pk,
                'patient_id': user.display_id,
                'full_name': user.display_name,
                'email': user.email,
                'phone_number': user.phone_number,
                'national_id': user.national_id,
                'status': user.status,
                'date_joined': user.date_joined,
                'profile': PatientProfileSerializer(
                    user.patient_profile, context={'include_medical': medical}
                ).data,
                'total_visits': user.total_visits,
                'appointments': AppointmentListSerializer(
                    history[:50], many=True, context={'request': request}
                ).data,
            }
        )

    def patch(self, request, pk):
        if not is_staff_role(request.user):
            self.permission_denied(request)
        user = self._get(request, pk)
        serializer = PatientWriteSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'id': user.pk, 'patient_id': user.display_id, 'full_name': user.display_name})

    put = patch
