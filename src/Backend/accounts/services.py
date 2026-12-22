"""Account lifecycle: creation, soft delete, password rules and reset codes."""

import logging
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import get_connection, send_mail
from django.core.validators import validate_email
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.exceptions import Conflict
from core.services import get_setting

from .models import (
    DoctorProfile, EmailLoginOTP, PasswordResetCode, PatientProfile, PhoneLoginOTP,
    SocialAccount, User,
)

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------
# passwords
# --------------------------------------------------------------------------

EGYPT_PHONE_RE = re.compile(r'^01[0125][0-9]{8}$')


def normalize_email(email):
    cleaned = str(email or '').strip().lower()
    if not cleaned:
        raise ValidationError({'email': 'Email is required.'})
    try:
        validate_email(cleaned)
    except DjangoValidationError:
        raise ValidationError({'email': 'Enter a valid email address.'})
    return cleaned


def validate_strict_egyptian_phone(phone, *, required=False):
    raw = to_ascii_digits((phone or '').strip())
    if not raw:
        if required:
            raise ValidationError({'phone_number': 'Phone number is required.'})
        return ''
    if re.search(r'[A-Za-z]', raw):
        raise ValidationError({
            'phone_number': 'Phone number must be 11 Egyptian digits starting with 010, 011, 012, or 015.'
        })
    compact = re.sub(r'[\s\-()]+', '', raw)
    if getattr(settings, 'STRICT_AUTH_CONSTRAINTS', True):
        if not EGYPT_PHONE_RE.fullmatch(compact):
            raise ValidationError({
                'phone_number': 'Phone number must be 11 Egyptian digits starting with 010, 011, 012, or 015.'
            })
        return compact
    normalized = normalize_phone(compact)
    if not EGYPT_PHONE_RE.fullmatch(normalized):
        raise ValidationError({
            'phone_number': 'Phone number must be 11 Egyptian digits starting with 010, 011, 012, or 015.'
        })
    return normalized


def validate_password_strength(password, *, field='password'):
    password = password or ''
    if len(password) > 128:
        raise ValidationError({field: 'Password must be at most 128 characters.'})
    min_length = max(8, int(get_setting('password_min_length') or 8))
    strict = getattr(settings, 'STRICT_AUTH_CONSTRAINTS', True)
    problems = []
    if len(password) < min_length:
        problems.append(f'at least {min_length} characters')
    if not re.search(r'[A-Z]', password):
        problems.append('an uppercase letter')
    if strict and not re.search(r'[a-z]', password):
        problems.append('a lowercase letter')
    if not re.search(r'\d', password):
        problems.append('a number')
    if strict and not re.search(r'[^A-Za-z0-9\s]', password):
        problems.append('a special character (e.g. \\, @, #, !)')
    if problems:
        raise ValidationError({field: f"Password must include {', '.join(problems)}."})
    return password


def sync_user_password(user):
    """If `plain_password` was edited directly in the database, sync Django's hash."""
    if settings.LOCAL_DEMO_PASSWORDS and user is not None and user.plain_password:
        if not user.has_usable_password() or not user.check_password(user.plain_password):
            user.set_password(user.plain_password)
            user.save(update_fields=['password'])


def verify_and_sync_user_password(user, raw_password):
    """Verify password, syncing `password` <-> `plain_password` in PostgreSQL."""
    if user is None:
        return False
    sync_user_password(user)
    if not user.check_password(raw_password or ''):
        return False
    if settings.LOCAL_DEMO_PASSWORDS and raw_password and user.plain_password != raw_password:
        user.plain_password = raw_password
        user.save(update_fields=['plain_password'])
    return True


def validate_full_name(name):
    cleaned = re.sub(r'\s+', ' ', (name or '').strip())
    if getattr(settings, 'STRICT_AUTH_CONSTRAINTS', True):
        if len(cleaned) < 2 or not re.search(r'[^\W\d_]', cleaned, re.UNICODE):
            raise ValidationError({'full_name': 'Enter a valid full name (at least 2 letters).'})
    return cleaned


# --------------------------------------------------------------------------
# names and usernames
# --------------------------------------------------------------------------

def split_full_name(full_name):
    parts = (full_name or '').strip().split(None, 1)
    return (parts[0] if parts else ''), (parts[1] if len(parts) > 1 else '')


def unique_username(base):
    base = re.sub(r'[^\w.@+-]', '', base)[:140] or 'user'
    candidate, n = base, 1
    while User.objects.filter(username__iexact=candidate).exists():
        n += 1
        candidate = f'{base}{n}'
    return candidate


# --------------------------------------------------------------------------
# creation
# --------------------------------------------------------------------------

@transaction.atomic
def create_user(*, role, email, password=None, full_name='', phone_number=None,
                username=None, invite=False, profile=None, **extra):
    """Create a user with the profile row its role needs.

    `password=None` makes the account unusable until the owner sets one via a
    reset code (that is the "secure invitation" the UI describes).
    """
    first, last = split_full_name(full_name)
    if not email and (role != User.Role.PATIENT or not (phone_number or extra.get('national_id'))):
        raise ValidationError({'email': 'Enter an email, national ID or phone number.'})
    # Never expose a phone number or national ID as a username.
    base = email.split('@')[0] if email else 'patient_' + secrets.token_hex(12)
    user = User(
        username=username or unique_username(base),
        email=email.lower() if email else None,
        first_name=first,
        last_name=last,
        phone_number=phone_number or None,
        role=role,
        **extra,
    )
    if password:
        user.set_password(password)
    else:
        user.set_unusable_password()
    user.is_staff = role == User.Role.ADMIN  # Django admin site access
    user.save()

    profile = profile or {}
    if role == User.Role.PATIENT:
        PatientProfile.objects.update_or_create(user=user, defaults=profile)
    elif role == User.Role.DOCTOR:
        from schedules.services import create_default_schedule
        doctor = DoctorProfile.objects.create(user=user, **profile)
        create_default_schedule(doctor)

    user._invite_email_sent = True
    if invite and user.email and not password:
        try:
            send_reset_code(user, invitation=True)
        except Exception as exc:
            # Never fail user creation if SMTP is unreachable or misconfigured.
            user._invite_email_sent = False
            logger.warning('Failed to send invitation email to %s: %s', user.email, exc)
    return user


# --------------------------------------------------------------------------
# deletion (soft)
# --------------------------------------------------------------------------

def soft_delete_user(user, *, acting_user):
    from appointments.models import Appointment

    if user.pk == acting_user.pk:
        raise Conflict('You cannot delete your own account.')
    if user.role == User.Role.ADMIN:
        remaining = User.objects.filter(
            role=User.Role.ADMIN, status=User.Status.ACTIVE, deleted_at__isnull=True
        ).exclude(pk=user.pk).count()
        if remaining == 0:
            raise Conflict('You cannot delete the last active administrator.')

    live = Appointment.objects.filter(
        status__in=Appointment.ACTIVE_STATUSES, start_at__gte=timezone.now()
    )
    if user.role == User.Role.DOCTOR:
        live = live.filter(doctor_id=user.pk)
    elif user.role == User.Role.PATIENT:
        live = live.filter(patient_id=user.pk)
    else:
        live = live.none()
    if live.exists():
        raise Conflict(
            'This user still has upcoming appointments. '
            'Reschedule or cancel them before deleting the account.'
        )

    user.deleted_at = timezone.now()
    user.set_unusable_password()
    user.save()
    if user.role == User.Role.DOCTOR:
        DoctorProfile.objects.filter(pk=user.pk).update(is_accepting_appointments=False)


def ensure_admin_remains(user, *, new_status=None, new_role=None):
    """Guard: the last active administrator can't be demoted or deactivated."""
    if user.role != User.Role.ADMIN or user.status != User.Status.ACTIVE:
        return
    losing_admin = (new_status and new_status != User.Status.ACTIVE) or (
        new_role and new_role != User.Role.ADMIN)
    if not losing_admin:
        return
    others = User.objects.filter(
        role=User.Role.ADMIN, status=User.Status.ACTIVE, deleted_at__isnull=True
    ).exclude(pk=user.pk).count()
    if others == 0:
        raise Conflict('You cannot disable or demote the last active administrator.')


# --------------------------------------------------------------------------
# reset codes
# --------------------------------------------------------------------------

def otp_mail_available():
    if settings.OTP_SMTP_ENABLED:
        return bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD)
    return settings.EMAIL_BACKEND not in {
        'django.core.mail.backends.console.EmailBackend', 'django.core.mail.backends.dummy.EmailBackend',
    }


def _mail_code(subject, body, user):
    options = {}
    if settings.OTP_SMTP_ENABLED:
        options['connection'] = get_connection(backend='django.core.mail.backends.smtp.EmailBackend')
    elif settings.EMAIL_BACKEND == 'django.core.mail.backends.dummy.EmailBackend':
        raise RuntimeError('Email delivery is disabled.')
    if not send_mail(subject, body, None, [user.email], fail_silently=False, **options):
        raise RuntimeError('Verification email was not accepted.')


@transaction.atomic
def _issue_code(model, user, **fields):
    # Serialize reservations across serverless instances, before any external I/O.
    now = timezone.now()
    if settings.OTP_RATE_LIMITS:
        is_sms = model is PhoneLoginOTP
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [920031 if is_sms else 920032])
        recent = model.objects.filter(created_at__gte=now - timedelta(days=1))
        personal = recent.filter(user=user)
        if (personal.filter(created_at__gte=now - timedelta(seconds=60)).exists()
                or personal.count() >= (5 if is_sms else 10)
                or recent.count() >= (settings.OTP_SMS_DAILY_LIMIT if is_sms else 80)):
            raise ValidationError({'detail': 'Too many code requests. Please wait before trying again.'})
    code = f'{secrets.randbelow(1_000_000):06d}'
    model.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
    record = model.objects.create(user=user, code_hash=make_password(code), **fields)
    return record, code


def send_reset_code(user, *, invitation=False):
    if not user.email:
        raise ValidationError({'email': 'Add an email address to this account first.'})
    record, code = _issue_code(PasswordResetCode, user)
    ttl = settings.PASSWORD_RESET_CODE_TTL_MINUTES
    if invitation:
        subject = 'Your One Day Hospital account invitation'
        body = (f'Hello {user.display_name},\n\nAn account was created for you. '
                f'Use this code to set your password: {code}\n'
                f'The code expires in {ttl} minutes.\n')
    else:
        subject = 'Your One Day Hospital verification code'
        body = (f'Your verification code is {code}.\n'
                f'It expires in {ttl} minutes. If you did not ask for it, ignore this email.\n')
    try:
        _mail_code(subject, body, user)
    except Exception:
        PasswordResetCode.objects.filter(pk=record.pk).update(used_at=timezone.now())
        raise
    return code  # returned for tests; never put it in an API response


def _latest_code(user):
    return PasswordResetCode.objects.filter(user=user, used_at__isnull=True).order_by('-created_at').first()


def _check_code(user, code, *, allow_verified=False):
    record = _latest_code(user)
    ttl = timedelta(minutes=settings.PASSWORD_RESET_CODE_TTL_MINUTES)
    already_verified = allow_verified and record is not None and record.verified_at is not None
    if (record is None or timezone.now() - record.created_at > ttl
            or (record.attempts >= settings.PASSWORD_RESET_MAX_ATTEMPTS and not already_verified)):
        raise ValidationError({'code': 'The code has expired. Request a new one.'})
    if not already_verified:
        record.attempts += 1
        record.save(update_fields=['attempts'])
    if not check_password(code, record.code_hash):
        raise ValidationError({'code': 'The code is incorrect.'})
    return record


def verify_reset_code(email, code):
    user = User.objects.filter(email__iexact=email, deleted_at__isnull=True).first()
    if user is None:
        raise ValidationError({'code': 'The code is incorrect.'})
    record = _check_code(user, code)
    record.verified_at = timezone.now()
    record.save(update_fields=['verified_at'])


def reset_password_with_code(email, code, new_password):
    user = User.objects.filter(email__iexact=email, deleted_at__isnull=True).first()
    if user is None:
        raise ValidationError({'code': 'The code is incorrect.'})
    sync_user_password(user)
    validate_password_strength(new_password)
    if user.has_usable_password() and user.check_password(new_password):
        raise ValidationError({'password': 'Your new password must be different from your previous one.'})
    record = _check_code(user, code, allow_verified=True)
    user.set_password(new_password)
    user.save()
    record.used_at = timezone.now()
    record.save(update_fields=['used_at'])
    return user


# --------------------------------------------------------------------------
# phone OTP sign-in
# --------------------------------------------------------------------------

ARABIC_DIGITS_TRANS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')


def to_ascii_digits(value):
    return (value or '').translate(ARABIC_DIGITS_TRANS)


def normalize_phone(phone):
    """Normalize local / +20 Egyptian phone numbers to comparable ASCII digits."""
    digits = re.sub(r'[^0-9]', '', to_ascii_digits(phone))
    if digits.startswith('0020') and len(digits) > 4:
        digits = digits[4:]
    elif digits.startswith('20') and len(digits) >= 12:
        digits = digits[2:]
    if len(digits) == 10 and digits.startswith('1'):
        digits = '0' + digits
    return digits


def mask_phone(phone):
    digits = normalize_phone(phone)
    if len(digits) <= 4:
        return '••••'
    return f"{'•' * max(4, len(digits) - 4)}{digits[-4:]}"


def find_user_by_phone(phone, *, portal=None):
    target = normalize_phone(phone)
    if len(target) < 8:
        raise ValidationError({'phone_number': 'Enter a valid phone number.'})

    qs = User.objects.filter(deleted_at__isnull=True).exclude(phone_number__isnull=True).exclude(phone_number='')
    matches = [u for u in qs if normalize_phone(u.phone_number) == target]
    if portal:
        portal_matches = [u for u in matches if u.role == portal]
        matches = portal_matches

    active_matches = [u for u in matches if u.status == User.Status.ACTIVE]
    if active_matches:
        return active_matches[0]
    if matches:
        raise ValidationError({'phone_number': 'This account is inactive or suspended. Contact administration.'})
    raise ValidationError({'phone_number': 'No active account is registered with this phone number.'})


def send_phone_otp(phone_number, *, portal=None):
    from . import sms

    user = find_user_by_phone(phone_number, portal=portal)
    record, code = _issue_code(PhoneLoginOTP, user, phone_number=normalize_phone(phone_number))
    delivery_token = None
    ttl = settings.PASSWORD_RESET_CODE_TTL_MINUTES
    if not getattr(settings, 'TESTING', False):
        if sms.is_sms_configured():
            if sms.delivery_channel() == 'whatsapp':
                otp_text = (
                    f'One Day Hospital\n'
                    f'Your login verification code (OTP) is: *{code}*\n'
                    f'Valid for {ttl} minutes. Do not share this code with anyone.'
                )
            else:
                otp_text = f'Your One Day Hospital login OTP is {code}. Valid for {ttl} minutes.'
            try:
                receipt = sms.send_sms(user.phone_number, otp_text)
                if sms.active_sms_provider() == 'httpsms':
                    delivery_token = signing.dumps([record.pk, receipt], salt='login-sms-status')
            except sms.SMSDeliveryError:
                PhoneLoginOTP.objects.filter(pk=record.pk).update(used_at=timezone.now())
                raise
        else:
            PhoneLoginOTP.objects.filter(pk=record.pk).update(used_at=timezone.now())
            raise sms.SMSDeliveryError(
                'WhatsApp / SMS gateway is not configured. Set GREENAPI_ID_INSTANCE / '
                'GREENAPI_API_TOKEN (or SMS credentials) in src/Backend/.env.',
                user_message=(
                    'Phone verification is currently unavailable. '
                    'Please sign in with your email and password or contact support.'
                ),
            )
    return user, delivery_token


def phone_otp_status(token):
    from . import sms

    try:
        record_id, message_id = signing.loads(token, salt='login-sms-status', max_age=120)
    except signing.BadSignature:
        raise ValidationError({'detail': 'Invalid or expired delivery reference.'}) from None
    active = PhoneLoginOTP.objects.filter(pk=record_id, used_at__isnull=True)
    if not active.exists() or sms.active_sms_provider() != 'httpsms':
        return 'unavailable'
    delivery = sms.httpsms_status(message_id)
    if delivery == 'failed':
        # Only invalidate this request, even if the user already requested a new code.
        active.update(used_at=timezone.now())
    return delivery


def _consume_login_code(model, user, code, **fields):
    ttl = timedelta(minutes=settings.PASSWORD_RESET_CODE_TTL_MINUTES)
    with transaction.atomic():
        record = (model.objects.select_for_update()
                  .filter(user=user, used_at__isnull=True, **fields).order_by('-created_at').first())
        if (record is None or timezone.now() - record.created_at > ttl
                or record.attempts >= settings.PASSWORD_RESET_MAX_ATTEMPTS):
            raise ValidationError({'code': 'The OTP code has expired. Request a new one.'})
        record.attempts += 1
        correct = check_password(to_ascii_digits(code).strip(), record.code_hash)
        if correct:
            record.used_at = timezone.now()
        record.save(update_fields=['attempts', 'used_at'])
    # Keep the failed attempt even when DRF returns a validation error.
    if not correct:
        raise ValidationError({'code': 'The OTP code is incorrect.'})
    user.last_login = timezone.now()
    user.save(update_fields=['last_login'])
    return user


def verify_phone_otp(phone_number, code, *, portal=None):
    user = find_user_by_phone(phone_number, portal=portal)
    return _consume_login_code(PhoneLoginOTP, user, code, phone_number=normalize_phone(phone_number))


def _active_email_user(email, portal):
    users = User.objects.filter(email__iexact=normalize_email(email), deleted_at__isnull=True,
                                status=User.Status.ACTIVE, is_active=True)
    return (users.filter(role=portal) if portal else users).first()


def send_email_otp(email, *, portal=None):
    if not otp_mail_available():
        raise ValidationError({'detail': 'Email verification is currently unavailable.'})
    user = _active_email_user(email, portal)
    if user is None:
        return
    record, code = _issue_code(EmailLoginOTP, user, email=user.email.lower())
    try:
        _mail_code('One Day Hospital sign-in code',
                   f'Your sign-in code is {code}. It expires in {settings.PASSWORD_RESET_CODE_TTL_MINUTES} '
                   'minutes. Do not share it. Ignore this message if you did not request it.', user)
    except Exception:
        EmailLoginOTP.objects.filter(pk=record.pk).update(used_at=timezone.now())
        raise ValidationError({'detail': 'Could not send the verification email. Please try again later.'})


def verify_email_otp(email, code, *, portal=None):
    user = _active_email_user(email, portal)
    if not user:
        raise ValidationError({'code': 'The OTP code is incorrect.'})
    return _consume_login_code(EmailLoginOTP, user, code, email=user.email.lower())


# --------------------------------------------------------------------------
# social OAuth sign-in (Google / Apple)
# --------------------------------------------------------------------------

@transaction.atomic
def authenticate_social_user(*, provider, provider_user_id, email, full_name='', portal=None):
    """Find or create a user from a verified Google/Apple OAuth identity."""
    from rest_framework.exceptions import AuthenticationFailed

    clean_email = (email or '').strip().lower()
    if not provider_user_id or not clean_email:
        raise ValidationError({'detail': 'Social account did not provide a valid verified email.'})

    social = (
        SocialAccount.objects
        .select_related('user')
        .filter(provider=provider, provider_user_id=provider_user_id, user__deleted_at__isnull=True)
        .first()
    )
    user = social.user if social else None
    is_new_user = False

    if user is None:
        user = User.objects.filter(email__iexact=clean_email, deleted_at__isnull=True).first()

    if user is not None:
        if user.status != User.Status.ACTIVE:
            raise AuthenticationFailed('This account is inactive or suspended. Contact administration.')
        if portal and user.role != portal:
            raise AuthenticationFailed('No active account matches the selected portal.')
    else:
        if portal and portal != User.Role.PATIENT:
            raise ValidationError({
                'detail': 'Staff accounts are created by the hospital admin. No staff account is linked to this email.'
            })
        if (
            User.objects.filter(email__iexact=clean_email, deleted_at__isnull=False).exists()
            or SocialAccount.objects.filter(
                provider=provider, provider_user_id=provider_user_id, user__deleted_at__isnull=False
            ).exists()
        ):
            raise ValidationError({
                'detail': 'This email belongs to a deactivated account. Contact hospital administration.'
            })
        user = create_user(
            role=User.Role.PATIENT,
            email=clean_email,
            password=None,
            full_name=(full_name or '').strip() or clean_email.split('@')[0],
        )
        is_new_user = True

    SocialAccount.objects.update_or_create(
        user=user,
        provider=provider,
        defaults={
            'provider_user_id': provider_user_id,
            'email': clean_email,
        },
    )
    user.last_login = timezone.now()
    user.save(update_fields=['last_login'])
    return user, is_new_user
