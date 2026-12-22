"""System settings with typed defaults, plus the role/permission matrix."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from rest_framework.exceptions import ValidationError

from .models import SystemSetting

SETTING_DEFINITIONS = {
    'hospital_name': {'default': 'Damanhour University Hospital', 'type': str, 'max_length': 150},
    'display_name': {'default': 'One Day Hospital', 'type': str, 'max_length': 150},
    'support_email': {'default': 'info@onedayhospital.dmu.edu.eg', 'type': str, 'max_length': 150},
    'support_phone': {'default': '', 'type': str, 'max_length': 40},
    'working_hours': {'default': 'Saturday – Thursday · 09:00 AM – 10:00 PM', 'type': str, 'max_length': 150},
    'currency': {'default': 'EGP', 'type': str, 'choices': ['EGP', 'USD', 'EUR']},
    'default_slot_duration': {'default': 30, 'type': int, 'min': 5, 'max': 240},
    'booking_window_days': {'default': 30, 'type': int, 'min': 1, 'max': 365},
    'notify_patients': {'default': True, 'type': bool},
    'email_notifications': {'default': True, 'type': bool},
    'sms_notifications': {'default': True, 'type': bool},
    'password_min_length': {'default': 8, 'type': int, 'min': 8, 'max': 64},
}

PUBLIC_SETTING_KEYS = [
    'hospital_name',
    'display_name',
    'support_email',
    'support_phone',
    'working_hours',
    'currency',
    'booking_window_days',
]

ROLE_PERMISSIONS_KEY = 'role_permissions'
PERMISSION_RESOURCES = [
    'appointments',
    'patients',
    'doctors_specialties',
    'schedules',
    'all_appointments',
    'payments',
    'reports',
    'users_settings',
]
PERMISSION_ACTIONS = ['view', 'create', 'edit', 'delete']
ROLES = ['admin', 'doctor', 'receptionist', 'patient']


def _grant(**resources):
    matrix = {r: {a: False for a in PERMISSION_ACTIONS} for r in PERMISSION_RESOURCES}
    for resource, actions in resources.items():
        for action in actions:
            matrix[resource][action] = True
    return matrix


DEFAULT_ROLE_PERMISSIONS = {
    'admin': {r: {a: True for a in PERMISSION_ACTIONS} for r in PERMISSION_RESOURCES},
    'doctor': _grant(
        appointments=['view', 'edit'],
        patients=['view'],
        doctors_specialties=['view'],
        schedules=['view', 'edit'],
    ),
    'receptionist': _grant(
        appointments=['view', 'create', 'edit'],
        patients=['view', 'create', 'edit'],
        doctors_specialties=['view'],
        schedules=['view', 'edit'],
        all_appointments=['view', 'create', 'edit'],
        payments=['view', 'create'],
    ),
    'patient': _grant(
        appointments=['view', 'create', 'edit'],
        doctors_specialties=['view'],
    ),
}


def get_setting(key):
    definition = SETTING_DEFINITIONS[key]
    row = SystemSetting.objects.filter(key=key).first()
    return row.value if row else definition['default']


def all_settings():
    stored = dict(SystemSetting.objects.filter(key__in=SETTING_DEFINITIONS).values_list('key', 'value'))
    return {k: stored.get(k, d['default']) for k, d in SETTING_DEFINITIONS.items()}


def validate_setting(key, value):
    d = SETTING_DEFINITIONS[key]
    if key in ('support_email', 'support_phone') and value == '':
        return value
    if d['type'] is bool:
        if not isinstance(value, bool):
            raise ValidationError({key: 'Must be true or false.'})
    elif d['type'] is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError({key: 'Must be a whole number.'})
        if value < d['min'] or value > d['max']:
            raise ValidationError({key: f'Must be between {d["min"]} and {d["max"]}.'})
    else:
        if not isinstance(value, str) or not value.strip():
            raise ValidationError({key: 'Must be a non-empty string.'})
        if 'choices' in d and value not in d['choices']:
            raise ValidationError({key: f'Must be one of: {", ".join(d["choices"])}.'})
        if len(value) > d.get('max_length', 255):
            raise ValidationError({key: 'Too long.'})
        if key == 'support_email':
            try:
                validate_email(value)
            except DjangoValidationError as exc:
                raise ValidationError({key: 'Enter a valid email address.'}) from exc
    return value


def update_settings(data, user):
    unknown = set(data) - set(SETTING_DEFINITIONS)
    if unknown:
        raise ValidationError({k: 'Unknown setting.' for k in sorted(unknown)})
    for key, value in data.items():
        value = validate_setting(key, value.strip() if isinstance(value, str) else value)
        SystemSetting.objects.update_or_create(key=key, defaults={'value': value, 'updated_by': user})
    return all_settings()


def get_role_permissions():
    row = SystemSetting.objects.filter(key=ROLE_PERMISSIONS_KEY).first()
    stored = row.value if row else {}
    result = {}
    for role in ROLES:
        result[role] = {
            r: {
                a: bool(stored.get(role, {}).get(r, {}).get(a, DEFAULT_ROLE_PERMISSIONS[role][r][a]))
                for a in PERMISSION_ACTIONS
            }
            for r in PERMISSION_RESOURCES
        }
    result['admin'] = DEFAULT_ROLE_PERMISSIONS['admin']  # administrators always keep full access
    return result


def update_role_permissions(data, user):
    if not isinstance(data, dict):
        raise ValidationError('Expected an object keyed by role.')
    current = get_role_permissions()
    for role, resources in data.items():
        if role not in ROLES:
            raise ValidationError({role: 'Unknown role.'})
        if role == 'admin':
            raise ValidationError({role: 'Administrator permissions cannot be changed.'})
        if not isinstance(resources, dict):
            raise ValidationError({role: 'Expected an object keyed by resource.'})
        for resource, actions in resources.items():
            if resource not in PERMISSION_RESOURCES:
                raise ValidationError({role: f'Unknown resource "{resource}".'})
            if not isinstance(actions, dict):
                raise ValidationError({role: f'"{resource}" must be an object keyed by action.'})
            for action, allowed in actions.items():
                if action not in PERMISSION_ACTIONS or not isinstance(allowed, bool):
                    raise ValidationError({role: f'Invalid action "{action}" for "{resource}".'})
                current[role][resource][action] = allowed
    SystemSetting.objects.update_or_create(
        key=ROLE_PERMISSIONS_KEY, defaults={'value': current, 'updated_by': user}
    )
    return current
