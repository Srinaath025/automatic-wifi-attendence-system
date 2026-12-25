#Environment-driven Django settings, database selection, CORS, JWT, Wi-Fi, and attendance configuration.


import os
import ipaddress
from datetime import datetime, timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.getenv("DJANGO_DEBUG", "False").strip().lower() in {
    "1", "true", "yes", "on"
}
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "local-development-only-key-not-for-deployment"
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is disabled."
        )
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1"
    ).split(",")
    if host.strip()
]


# Application definition

INSTALLED_APPS = [
    'rest_framework',
    'corsheaders',
    'employees',
    'attendance',
    'wifi_integration',
    'core',
    'rest_framework_simplejwt.token_blacklist',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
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


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

DB_ENGINE = os.getenv("DB_ENGINE", "django.db.backends.mysql")
if DB_ENGINE == "django.db.backends.sqlite3":
    DATABASES = {
        "default": {
            "ENGINE": DB_ENGINE,
            "NAME": os.getenv("DB_SQLITE_NAME", str(BASE_DIR / "db.sqlite3")),
        }
    }
elif DB_ENGINE == "django.db.backends.mysql":
    missing_database_settings = [
        name for name in ("DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT")
        if not os.getenv(name)
    ]
    if missing_database_settings:
        raise ImproperlyConfigured(
            "Missing MySQL configuration: " + ", ".join(missing_database_settings)
        )
    DATABASES = {
        "default": {
            "ENGINE": DB_ENGINE,
            "NAME": os.environ["DB_NAME"],
            "USER": os.environ["DB_USER"],
            "PASSWORD": os.environ["DB_PASSWORD"],
            "HOST": os.environ["DB_HOST"],
            "PORT": os.environ["DB_PORT"],
            "OPTIONS": {"charset": "utf8mb4"},
        }
    }
else:
    raise ImproperlyConfigured(
        "DB_ENGINE must be django.db.backends.mysql or django.db.backends.sqlite3."
    )


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Asia/Kolkata'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = 'static/'


CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174",
    ).split(",")
    if origin.strip()
]
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CSRF_TRUSTED_ORIGINS", ",".join(CORS_ALLOWED_ORIGINS)
    ).split(",")
    if origin.strip()
]

WIFI_EVENT_PROVIDER = os.getenv("WIFI_EVENT_PROVIDER", "hmac_webhook")
WIFI_EVENT_SECRET = os.getenv("WIFI_EVENT_SECRET", "")
try:
    WIFI_SESSION_GRACE_SECONDS = int(
        os.getenv("WIFI_SESSION_GRACE_SECONDS", "900")
    )
except ValueError as exc:
    raise ImproperlyConfigured(
        "WIFI_SESSION_GRACE_SECONDS must be an integer."
    ) from exc
if WIFI_SESSION_GRACE_SECONDS < 0:
    raise ImproperlyConfigured(
        "WIFI_SESSION_GRACE_SECONDS must be zero or greater."
    )

WIFI_LOCAL_MONITOR_ENABLED = os.getenv(
    "WIFI_LOCAL_MONITOR_ENABLED", "False"
).strip().lower() in {"1", "true", "yes", "on"}
WIFI_LOCAL_MONITOR_INTERFACE = os.getenv(
    "WIFI_LOCAL_MONITOR_INTERFACE", ""
).strip()
WIFI_LOCAL_MONITOR_OFFICE_SUBNET = os.getenv(
    "WIFI_LOCAL_MONITOR_OFFICE_SUBNET", ""
).strip()
WIFI_LOCAL_MONITOR_DEVICE_IDENTIFIER = os.getenv(
    "WIFI_LOCAL_MONITOR_DEVICE_IDENTIFIER", ""
).strip()
try:
    WIFI_LOCAL_MONITOR_POLL_SECONDS = int(
        os.getenv("WIFI_LOCAL_MONITOR_POLL_SECONDS", "30")
    )
    WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS = int(
        os.getenv("WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS", "60")
    )
except ValueError as exc:
    raise ImproperlyConfigured(
        "Local Wi-Fi monitor intervals must be integers."
    ) from exc
WIFI_LOCAL_MONITOR_STATE_FILE = Path(
    os.getenv(
        "WIFI_LOCAL_MONITOR_STATE_FILE",
        str(BASE_DIR / ".wifi-monitor-state.json"),
    )
).expanduser()
if not WIFI_LOCAL_MONITOR_STATE_FILE.is_absolute():
    WIFI_LOCAL_MONITOR_STATE_FILE = BASE_DIR / WIFI_LOCAL_MONITOR_STATE_FILE

if WIFI_LOCAL_MONITOR_ENABLED:
    if not WIFI_LOCAL_MONITOR_INTERFACE:
        raise ImproperlyConfigured(
            "WIFI_LOCAL_MONITOR_INTERFACE must name the laptop's Wi-Fi adapter."
        )
    if not WIFI_LOCAL_MONITOR_OFFICE_SUBNET:
        raise ImproperlyConfigured(
            "WIFI_LOCAL_MONITOR_OFFICE_SUBNET must contain the authorized office CIDR."
        )
    try:
        ipaddress.ip_network(WIFI_LOCAL_MONITOR_OFFICE_SUBNET, strict=False)
    except ValueError as exc:
        raise ImproperlyConfigured(
            "WIFI_LOCAL_MONITOR_OFFICE_SUBNET must be a valid IPv4 CIDR."
        ) from exc
    if ":" in WIFI_LOCAL_MONITOR_OFFICE_SUBNET:
        raise ImproperlyConfigured(
            "WIFI_LOCAL_MONITOR_OFFICE_SUBNET must be an IPv4 CIDR."
        )
    if WIFI_LOCAL_MONITOR_POLL_SECONDS < 1 or (
        WIFI_SESSION_GRACE_SECONDS > 0
        and WIFI_LOCAL_MONITOR_POLL_SECONDS >= WIFI_SESSION_GRACE_SECONDS
    ):
        raise ImproperlyConfigured(
            "WIFI_LOCAL_MONITOR_POLL_SECONDS must be positive and, when "
            "grace is enabled, shorter than WIFI_SESSION_GRACE_SECONDS."
        )
    if WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS < 1 or (
        WIFI_SESSION_GRACE_SECONDS > 0
        and WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS >= WIFI_SESSION_GRACE_SECONDS
    ):
        raise ImproperlyConfigured(
            "WIFI_LOCAL_MONITOR_HEARTBEAT_SECONDS must be positive and, "
            "when grace is enabled, shorter than WIFI_SESSION_GRACE_SECONDS."
        )

try:
    ATTENDANCE_WORKING_DAYS = tuple(
        sorted({
            int(day.strip())
            for day in os.getenv(
                "ATTENDANCE_WORKING_DAYS", "0,1,2,3,4,5"
            ).split(",")
        })
    )
except ValueError as exc:
    raise ImproperlyConfigured(
        "ATTENDANCE_WORKING_DAYS must be comma-separated integers from 0 to 6."
    ) from exc
if not ATTENDANCE_WORKING_DAYS or any(
    day < 0 or day > 6 for day in ATTENDANCE_WORKING_DAYS
):
    raise ImproperlyConfigured(
        "ATTENDANCE_WORKING_DAYS must include at least one weekday from 0 to 6."
    )

attendance_shift_start = os.getenv(
    "ATTENDANCE_SHIFT_START_TIME", "10:00"
).strip()
attendance_shift_end = os.getenv(
    "ATTENDANCE_SHIFT_END_TIME", "18:00"
).strip()
try:
    ATTENDANCE_SHIFT_START_TIME = datetime.strptime(
        attendance_shift_start, "%H:%M"
    ).time()
    ATTENDANCE_SHIFT_END_TIME = datetime.strptime(
        attendance_shift_end, "%H:%M"
    ).time()
except ValueError as exc:
    raise ImproperlyConfigured(
        "ATTENDANCE_SHIFT_START_TIME and ATTENDANCE_SHIFT_END_TIME "
        "must use 24-hour HH:MM format."
    ) from exc
if (
    ATTENDANCE_SHIFT_START_TIME.strftime("%H:%M") != attendance_shift_start
    or ATTENDANCE_SHIFT_END_TIME.strftime("%H:%M") != attendance_shift_end
    or ATTENDANCE_SHIFT_START_TIME >= ATTENDANCE_SHIFT_END_TIME
):
    raise ImproperlyConfigured(
        "Attendance shift times must be valid HH:MM values and the end "
        "must be later than the start."
    )
try:
    ATTENDANCE_LATE_GRACE_MINUTES = int(
        os.getenv("ATTENDANCE_LATE_GRACE_MINUTES", "15")
    )
except ValueError as exc:
    raise ImproperlyConfigured(
        "ATTENDANCE_LATE_GRACE_MINUTES must be an integer from 0 to 1439."
    ) from exc
if not 0 <= ATTENDANCE_LATE_GRACE_MINUTES < 1440:
    raise ImproperlyConfigured(
        "ATTENDANCE_LATE_GRACE_MINUTES must be an integer from 0 to 1439."
    )

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PAGINATION_CLASS': 'core.pagination.StandardResultsSetPagination',
    'PAGE_SIZE': 25,
    'DEFAULT_THROTTLE_RATES': {
        'registration': '5/hour',
        'admin_registration': '5/hour',
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
}

SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31_536_000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
