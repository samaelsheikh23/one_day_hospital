"""
Django settings for the clinic booking project.

Every value that differs between machines can be overridden with an
environment variable. Secrets (SECRET_KEY, DB password, e-mail password) have
NO production defaults: set them in the environment (hosting dashboard, .env).
"""

import os
import sys
from datetime import timedelta
from pathlib import Path

import dj_database_url
from corsheaders.defaults import default_headers, default_methods
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(env_path):
    """Load simple KEY=VALUE pairs from .env without overriding real environment variables."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, val = line.split('=', 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, val)


if not os.environ.get('DATABASE_URL'):
    _load_dotenv(BASE_DIR / '.env')


def env_bool(name, default):
    return os.environ.get(name, str(default)).lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [v.strip() for v in os.environ.get(name, default).split(',') if v.strip()]


TESTING = 'test' in sys.argv
if TESTING:
    # The test package lives alongside src, outside the deployed Django project.
    sys.path.insert(0, str(BASE_DIR.parents[1]))
    TEST_RUNNER = 'tests.runner.ProjectTestRunner'

GEMINI_MODEL = os.getenv('GEMINI_MODEL', '').strip() or 'gemini-3.1-flash-lite'
_default_assistant = 'gemini' if os.getenv('GEMINI_API_KEY', '').strip() else 'ollama'
ASSISTANT_PROVIDER = 'rules' if TESTING else os.getenv('ASSISTANT_PROVIDER', _default_assistant).strip().lower()
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'qwen3:4b-instruct').strip()
OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://127.0.0.1:11434').rstrip('/')
STRICT_AUTH_CONSTRAINTS = env_bool('STRICT_AUTH_CONSTRAINTS', not TESTING)


# ---------------------------------------------------------------------------
# Core / security
# ---------------------------------------------------------------------------
# DEBUG defaults to True for local development only. In production set
# DJANGO_DEBUG=False.
DEBUG = env_bool('DJANGO_DEBUG', not os.getenv('DATABASE_URL'))
LOCAL_DEMO_PASSWORDS = (
    DEBUG and not os.getenv('DATABASE_URL') and not os.getenv('VERCEL')
    and env_bool('LOCAL_DEMO_PASSWORDS', TESTING)
)

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if DEBUG:
        # Local development only. Never used when DJANGO_DEBUG=False.
        SECRET_KEY = 'dev-only-insecure-key-do-not-use-in-production'
    else:
        raise ImproperlyConfigured(
            'DJANGO_SECRET_KEY environment variable is required when DEBUG is False.'
        )

ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS')
if DEBUG and not ALLOWED_HOSTS:
    ALLOWED_HOSTS = ['*']
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')
for variable in ('VERCEL_URL', 'VERCEL_PROJECT_PRODUCTION_URL'):
    deployment_host = os.environ.get(variable)
    if deployment_host:
        if deployment_host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(deployment_host)
        CSRF_TRUSTED_ORIGINS.append(f'https://{deployment_host}')

SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin-allow-popups'

if not DEBUG:
    # HTTPS terminates at the hosting provider.
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = env_bool('DJANGO_SECURE_SSL_REDIRECT', True)
    SECURE_REDIRECT_EXEMPT = [r'^api/health/$']
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_HSTS_SECONDS', 3600))
    SECURE_CONTENT_TYPE_NOSNIFF = True


# ---------------------------------------------------------------------------
# Applications / middleware
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.postgres',

    'corsheaders',
    'rest_framework',

    'core',
    'specialties',
    'accounts',
    'schedules',
    'appointments',
    'notifications',
    'reports',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
# PostgreSQL is required: the double-booking guard is an exclusion constraint
# (btree_gist), which SQLite cannot enforce.
#
# Production: set DATABASE_URL to the TLS session pooler URL.
# Local development: set DB_NAME / DB_USER / DB_PASSWORD / DB_HOST / DB_PORT.
if os.environ.get('DATABASE_URL'):
    DATABASES = {
        'default': dj_database_url.config(
            conn_max_age=0 if os.getenv('VERCEL') else 60,
            conn_health_checks=True,
        )
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'clinic_booking_db'),
            'USER': os.environ.get('DB_USER', 'postgres'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }


AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# ---------------------------------------------------------------------------
# Internationalization
# ---------------------------------------------------------------------------
LANGUAGE_CODE = 'en-us'

# Doctor working hours are wall-clock times in the hospital's time zone.
TIME_ZONE = 'Africa/Cairo'
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Static files (served by WhiteNoise in production)
# ---------------------------------------------------------------------------
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
# Console backend by default (codes and invitations print to the log).
# For real delivery set EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
# plus the EMAIL_HOST* variables below.
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '').strip()
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '').strip()
_default_email_backend = (
    'django.core.mail.backends.smtp.EmailBackend'
    if EMAIL_HOST_USER and EMAIL_HOST_PASSWORD
    else 'django.core.mail.backends.console.EmailBackend'
)
EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND', '').strip() or _default_email_backend
EMAIL_HOST = os.environ.get('EMAIL_HOST', '').strip() or ('smtp.gmail.com' if EMAIL_HOST_USER else 'localhost')
if EMAIL_HOST == 'smtp.gmail.com':
    EMAIL_HOST_PASSWORD = EMAIL_HOST_PASSWORD.replace(' ', '')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '').strip() or 587)
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
EMAIL_TIMEOUT = int(os.environ.get('EMAIL_TIMEOUT', '').strip() or 15)
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', '').strip() or EMAIL_HOST_USER or 'no-reply@example.org'
CONTACT_US_SMTP_ENABLED = not TESTING and env_bool('CONTACT_US_SMTP_ENABLED', False)
# IT Support has a separate inbox. Contact Us uses the hospital's public support_email.
SUPPORT_EMAIL = os.environ.get('SUPPORT_EMAIL', '').strip() or EMAIL_HOST_USER

AUTH_USER_MODEL = 'accounts.User'


# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
# Development: all origins allowed while DEBUG is True.
# Production: set CORS_ALLOWED_ORIGINS, e.g. https://samaelsheikh23.github.io
# (scheme + host only, no path, no trailing slash).
CORS_ALLOW_ALL_ORIGINS = env_bool('CORS_ALLOW_ALL_ORIGINS', DEBUG)
CORS_ALLOWED_ORIGINS = env_list(
    'CORS_ALLOWED_ORIGINS',
    'https://samaelsheikh23.github.io,'
    'http://127.0.0.1:5500,http://localhost:5500,'
    'http://127.0.0.1:3000,http://localhost:3000,'
    'http://127.0.0.1:5173,http://localhost:5173,'
    'http://127.0.0.1:8080,http://localhost:8080,'
    'http://127.0.0.1:8000,http://localhost:8000',
)
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = list(default_headers) + [
    'authorization',
    'content-type',
]
CORS_ALLOW_METHODS = list(default_methods)
CORS_EXPOSE_HEADERS = ['Content-Disposition']


# ---------------------------------------------------------------------------
# Django REST framework / JWT
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'core.pagination.StandardPagination',
    'PAGE_SIZE': 20,
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'UPDATE_LAST_LOGIN': True,
}

# Password reset codes (6 digits, emailed via SMTP).
# The hosted site sends verification codes only. All other mail stays disabled.
OTP_SMTP_ENABLED = env_bool('OTP_SMTP_ENABLED', False)
OTP_RATE_LIMITS = not TESTING
OTP_SMS_DAILY_LIMIT = int(os.environ.get('OTP_SMS_DAILY_LIMIT', '20'))
PASSWORD_RESET_CODE_TTL_MINUTES = 10
PASSWORD_RESET_MAX_ATTEMPTS = 5

# Real WhatsApp / SMS gateway configuration for Phone & OTP Login.
GREENAPI_URL = os.environ.get('GREENAPI_URL', '').strip() or 'https://api.green-api.com'
GREENAPI_ID_INSTANCE = os.environ.get('GREENAPI_ID_INSTANCE', '').strip()
GREENAPI_API_TOKEN = os.environ.get('GREENAPI_API_TOKEN', '').strip()
TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID', '').strip()
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN', '').strip()
TWILIO_FROM_NUMBER = os.environ.get('TWILIO_FROM_NUMBER', '').strip()
HTTPSMS_API_KEY = os.environ.get('HTTPSMS_API_KEY', '').strip()
HTTPSMS_FROM_NUMBER = os.environ.get('HTTPSMS_FROM_NUMBER', '').strip()
HTTPSMS_FALLBACK_FROM_NUMBER = os.environ.get('HTTPSMS_FALLBACK_FROM_NUMBER', '').strip()
SMSGATE_URL = os.environ.get('SMSGATE_URL', '').strip()
SMSGATE_USERNAME = os.environ.get('SMSGATE_USERNAME', '').strip()
SMSGATE_PASSWORD = os.environ.get('SMSGATE_PASSWORD', '').strip()
SMSMISR_USERNAME = os.environ.get('SMSMISR_USERNAME', '').strip()
SMSMISR_PASSWORD = os.environ.get('SMSMISR_PASSWORD', '').strip()
SMSMISR_SENDER = os.environ.get('SMSMISR_SENDER', '').strip()
SMSMISR_ENVIRONMENT = os.environ.get('SMSMISR_ENVIRONMENT', '').strip() or '1'
SMS_WEBHOOK_URL = os.environ.get('SMS_WEBHOOK_URL', '').strip()
SMS_WEBHOOK_API_KEY = os.environ.get('SMS_WEBHOOK_API_KEY', '').strip()

# Social OAuth (Google Sign-In & Sign in with Apple)
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '').strip()
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '').strip()
APPLE_CLIENT_ID = os.environ.get('APPLE_CLIENT_ID', '').strip()
