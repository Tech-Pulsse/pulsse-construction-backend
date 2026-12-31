"""
Django settings for the Pulsse Construction backend.

Every secret and every value that differs between machines comes from `.env`
(see `.env.example`). Nothing here should need editing to run locally.
"""

import os
import zoneinfo
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_bool(name, default='False'):
    return os.environ.get(name, default).strip().lower() in ('true', '1', 'yes')


def env_list(name, default=''):
    return [item.strip() for item in os.environ.get(name, default).split(',') if item.strip()]


SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    raise ImproperlyConfigured('SECRET_KEY must be set in .env.')

DEBUG = env_bool('DEBUG')
ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',  # logout + one-time refresh tokens
    'corsheaders',
    'drf_spectacular',

    # Local
    'core.apps.CoreConfig',
    'apps.organizations.apps.OrganizationsConfig',
    'apps.accounts.apps.AccountsConfig',
    'apps.cameras.apps.CamerasConfig',
    'apps.edge.apps.EdgeConfig',
    'apps.events.apps.EventsConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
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
ASGI_APPLICATION = 'config.asgi.application'


# Database: local PostgreSQL. Create it once with scripts/create_local_db.sql.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'construction_db'),
        'USER': os.environ.get('DB_USER', 'construction_user'),
        'PASSWORD': os.environ.get('DB_PASSWORD', ''),
        'HOST': os.environ.get('DB_HOST', '127.0.0.1'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}


AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'  # stored times are UTC; each organization / branch has its own local time zone
# Time zone a new organization starts with (IANA name).
DEFAULT_TIME_ZONE = os.environ.get('DEFAULT_TIME_ZONE', 'Asia/Riyadh')
try:
    zoneinfo.ZoneInfo(DEFAULT_TIME_ZONE)
except (zoneinfo.ZoneInfoNotFoundError, ValueError):
    raise ImproperlyConfigured(f"DEFAULT_TIME_ZONE '{DEFAULT_TIME_ZONE}' is not a known time zone.")
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Uploaded files (alert photos). Never served as public links: the API sends them
# after a permission or signed-link check.
MEDIA_ROOT = Path(os.environ.get('MEDIA_ROOT', BASE_DIR / 'media'))

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# Django REST Framework
# Every endpoint gets these unless the view says otherwise.
REST_FRAMEWORK = {
    # JWT, and the user's organization must be active.
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'core.authentication.ActiveJWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    # JSON only. Form data would read a missing true/false field as false.
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
    ],
    'TEST_REQUEST_DEFAULT_FORMAT': 'json',
    'DEFAULT_PAGINATION_CLASS': 'core.pagination.StandardPagination',
    # One error shape for the whole API: {message, detail, code, errors?}.
    'EXCEPTION_HANDLER': 'core.exceptions.api_exception_handler',
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    # Slows down password guessing and email flooding (per IP).
    'DEFAULT_THROTTLE_RATES': {
        'login': os.environ.get('LOGIN_RATE_LIMIT', '10/min'),
        'password_forgot': os.environ.get('PASSWORD_FORGOT_RATE_LIMIT', '5/hour'),
    },
}


# JWT
# - The access token is short-lived and sent on every request.
# - The refresh token is used once to get a new pair, then it is blacklisted.
# - "Remember me" only changes how long the refresh token lives.
JWT_ACCESS_MINUTES = int(os.environ.get('JWT_ACCESS_TOKEN_MINUTES', '15'))
JWT_REFRESH_DAYS = int(os.environ.get('JWT_REFRESH_TOKEN_DAYS', '1'))
JWT_REMEMBER_ME_REFRESH_DAYS = int(os.environ.get('JWT_REMEMBER_ME_REFRESH_TOKEN_DAYS', '30'))

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=JWT_ACCESS_MINUTES),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=JWT_REFRESH_DAYS),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
    # Tokens carry a hash of the password, so changing it signs out every device.
    'CHECK_REVOKE_TOKEN': True,
    'CHECK_USER_IS_ACTIVE': True,
}

REMEMBER_ME_REFRESH_LIFETIME = timedelta(days=JWT_REMEMBER_ME_REFRESH_DAYS)

REFRESH_COOKIE_NAME = 'pcw_refresh'
REFRESH_COOKIE_PATH = '/api/auth/'
REFRESH_COOKIE_SECURE = not DEBUG
REFRESH_COOKIE_SAMESITE = os.environ.get('REFRESH_COOKIE_SAMESITE', 'Strict').strip().capitalize()
if REFRESH_COOKIE_SAMESITE not in ('Strict', 'Lax', 'None'):
    raise ImproperlyConfigured('REFRESH_COOKIE_SAMESITE must be Strict, Lax or None.')
if REFRESH_COOKIE_SAMESITE == 'None' and not REFRESH_COOKIE_SECURE:
    raise ImproperlyConfigured('REFRESH_COOKIE_SAMESITE=None needs DEBUG=False (a secure cookie).')


# API docs (drf-spectacular): /api/docs/, /api/redoc/, /api/schema/.
# Staff only. Sign in at /admin/ first, then open the docs in the same browser.
SPECTACULAR_SETTINGS = {
    'TITLE': 'Pulsse Construction API',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SERVE_PERMISSIONS': ['rest_framework.permissions.IsAdminUser'],
    'SERVE_AUTHENTICATION': [
        'rest_framework.authentication.SessionAuthentication',
        'core.authentication.ActiveJWTAuthentication',
    ],
    'COMPONENT_SPLIT_REQUEST': True,
    # Several fields are called "status" with different choices: name each list.
    'ENUM_NAME_OVERRIDES': {
        'AlertStatusEnum': 'core.enums.AlertStatus',
        'CameraStateEnum': 'core.enums.CameraState',
        'AlertResolveStatusEnum': ['resolved', 'false_alarm'],
    },
}


# AI boxes: the API address put in each box's .env (API_BASE_URL).
# Blank: taken from the request that creates the box token.
PUBLIC_API_BASE_URL = os.environ.get('PUBLIC_API_BASE_URL', '').rstrip('/')


# Camera live view. The frontend asks for a short-lived stream token and gives it to the
# streaming server, which checks it with STREAM_TOKEN_SIGNING_KEY (HS256).
# Set a separate key in production, so the streaming server never needs SECRET_KEY.
STREAM_TOKEN_SIGNING_KEY = os.environ.get('STREAM_TOKEN_SIGNING_KEY') or SECRET_KEY
STREAM_TOKEN_MINUTES = int(os.environ.get('STREAM_TOKEN_MINUTES', '60'))  # default lifetime; callers may ask 1-1440
# Player address; {organization_id} and {stream_id} are filled in. Blank: no playback_url is returned.
# Example: https://stream.example.com/organization/{organization_id}/camera/{stream_id}/index.m3u8
STREAM_PLAYBACK_URL_TEMPLATE = os.environ.get('STREAM_PLAYBACK_URL_TEMPLATE', '')


# Password reset
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:5173').rstrip('/')
# The emailed link: {FRONTEND_URL}{PASSWORD_RESET_PATH}?token=...
PASSWORD_RESET_PATH = os.environ.get('PASSWORD_RESET_PATH', '/reset-password')
PASSWORD_RESET_TOKEN_LIFETIME = timedelta(minutes=int(os.environ.get('PASSWORD_RESET_TOKEN_MINUTES', '60')))


# Email. 'console' prints emails in the server terminal (local development);
# set EMAIL_BACKEND=smtp and the EMAIL_* values to really send them.
_EMAIL_BACKENDS = {
    'console': 'django.core.mail.backends.console.EmailBackend',
    'smtp': 'django.core.mail.backends.smtp.EmailBackend',
}
EMAIL_BACKEND = _EMAIL_BACKENDS.get(os.environ.get('EMAIL_BACKEND', 'console'), _EMAIL_BACKENDS['console'])
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', 'True')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'Pulsse <noreply@pulsse.io>')


# CORS: the frontend's origin(s), comma-separated.
CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173')
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')


# Security headers (turn the HTTPS ones on in production via .env)
SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT')
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True


# Logging: console + a rotating file in logs/ (5 files of 5 MB).
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
LOG_DIR = BASE_DIR / 'logs'
LOG_DIR.mkdir(exist_ok=True)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {'format': '{asctime} {levelname} {name}: {message}', 'style': '{'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'standard'},
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOG_DIR / 'app.log',
            'maxBytes': 5 * 1024 * 1024,
            'backupCount': 5,
            'formatter': 'standard',
        },
    },
    'root': {'handlers': ['console', 'file'], 'level': 'WARNING'},
    'loggers': {
        'django': {'handlers': ['console', 'file'], 'level': 'INFO', 'propagate': False},
        # 4xx answers are normal API use; log only server errors (5xx).
        'django.request': {'handlers': ['console', 'file'], 'level': 'ERROR', 'propagate': False},
        'apps': {'handlers': ['console', 'file'], 'level': LOG_LEVEL, 'propagate': False},
        'core': {'handlers': ['console', 'file'], 'level': LOG_LEVEL, 'propagate': False},
    },
}
