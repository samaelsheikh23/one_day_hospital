"""Account lifecycle: creation, soft delete, password rules and reset codes."""

import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.exceptions import Conflict
from core.services import get_setting

from .models import DoctorProfile, PasswordResetCode, PatientProfile, User


# --------------------------------------------------------------------------
# passwords
# --------------------------------------------------------------------------

def validate_password_strength(password):
    min_length = get_setting('password_min_length')
    problems = []
    if len(password) < min_length:
        problems.append(f'at least {min_length} characters')
    if not re.search(r'\d', password):
        problems.append('a number')
    if not re.search(r'[A-Z]', password):
        problems.append('an uppercase letter')
    if problems:
        raise ValidationError({'password': f"Password must include {', '.join(problems)}."})
    return password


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
    user = User(
        username=username or unique_username(email.split('@')[0]),
        email=email.lower(),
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
        DoctorProfile.objects.create(user=user, **profile)

    if invite and not password:
        send_reset_code(user, invitation=True)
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

def send_reset_code(user, *, invitation=False):
    code = f'{secrets.randbelow(1_000_000):06d}'
    PasswordResetCode.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())
    PasswordResetCode.objects.create(user=user, code_hash=make_password(code))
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
    send_mail(subject, body, None, [user.email], fail_silently=True)
    return code  # returned for tests; never put it in an API response


def _latest_code(user):
    return PasswordResetCode.objects.filter(user=user, used_at__isnull=True).order_by('-created_at').first()


def _check_code(user, code):
    record = _latest_code(user)
    ttl = timedelta(minutes=settings.PASSWORD_RESET_CODE_TTL_MINUTES)
    if (record is None or timezone.now() - record.created_at > ttl
            or record.attempts >= settings.PASSWORD_RESET_MAX_ATTEMPTS):
        raise ValidationError({'code': 'The code has expired. Request a new one.'})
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
    validate_password_strength(new_password)
    if user.has_usable_password() and user.check_password(new_password):
        raise ValidationError({'password': 'Your new password must be different from your previous one.'})
    record = _check_code(user, code)
    user.set_password(new_password)
    user.save()
    record.used_at = timezone.now()
    record.save(update_fields=['used_at'])
    return user
