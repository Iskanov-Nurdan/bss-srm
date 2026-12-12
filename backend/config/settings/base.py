"""Базовые настройки. Всё конфигурируется через переменные окружения (django-environ)."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import environ
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False) if (BASE_DIR / ".env").exists() else None

SECRET_KEY = env("DJANGO_SECRET_KEY", default="")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "channels",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "django_filters",
    "storages",
    "apps.common",
    "apps.accounts",
    "apps.organizations",
    "apps.directory",
    "apps.education",
    "apps.legal",
    "apps.crm",
    "apps.employees",
    "apps.tasks",
    "apps.documents",
    "apps.calendar_events",
    "apps.notifications",
    "apps.reports",
    "apps.audit",
    "apps.timekeeping",
    "apps.platform_events",
    "apps.workflow",
    "apps.finance",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.audit.middleware.RequestContextMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# --- БД ---
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DATABASES["default"]["ATOMIC_REQUESTS"] = False
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Redis: db0 - Celery broker, db1 - cache и WS-тикеты, db2 - channel layer ---
REDIS_URL = env("REDIS_URL", default="redis://redis:6379")
REDIS_BROKER_URL = f"{REDIS_URL}/0"
REDIS_CACHE_URL = f"{REDIS_URL}/1"
REDIS_CHANNELS_URL = f"{REDIS_URL}/2"

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_CACHE_URL,
        "KEY_PREFIX": "crm",
    }
}
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_CHANNELS_URL]},
    }
}

# --- Локаль ---
LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --- Статика и файлы ---
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

FILE_MAX_SIZE_MB = env.int("FILE_MAX_SIZE_MB", default=50)
AVATAR_MAX_SIZE_MB = env.int("AVATAR_MAX_SIZE_MB", default=5)
PREVIEW_MAX_SIZE_MB = env.int("PREVIEW_MAX_SIZE_MB", default=20)
# Django держит в памяти только небольшие загрузки; крупные уходят во временные файлы
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

AWS_ACCESS_KEY_ID = env("S3_ACCESS_KEY", default="")
AWS_SECRET_ACCESS_KEY = env("S3_SECRET_KEY", default="")
AWS_STORAGE_BUCKET_NAME = env("S3_BUCKET", default="crm-files")
AWS_S3_ENDPOINT_URL = env("S3_ENDPOINT_URL", default="http://minio:9000")
AWS_S3_REGION_NAME = env("S3_REGION", default="us-east-1")
AWS_S3_ADDRESSING_STYLE = "path"
AWS_S3_SIGNATURE_VERSION = "s3v4"
AWS_DEFAULT_ACL = None
AWS_QUERYSTRING_AUTH = False
AWS_S3_FILE_OVERWRITE = True

STORAGES = {
    "default": {"BACKEND": "storages.backends.s3.S3Storage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# --- Пароли ---
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Прокси / cookie ---
NUM_PROXIES = 1
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
AUTH_COOKIE_SECURE = env.bool("AUTH_COOKIE_SECURE", default=True)
AUTH_COOKIE_NAME = "crm_refresh"
AUTH_COOKIE_PATH = "/api/v1/auth/"
CSRF_COOKIE_SECURE = AUTH_COOKIE_SECURE
CSRF_COOKIE_SAMESITE = "Strict"
CSRF_FAILURE_VIEW = "apps.common.views.csrf_failure"
SESSION_COOKIE_SECURE = AUTH_COOKIE_SECURE
REFRESH_GRACE_SECONDS = 20

# --- DRF ---
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.CrmJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["apps.accounts.permissions.IsActiveAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": ["apps.common.throttles.UserRateThrottle"],
    "EXCEPTION_HANDLER": "apps.common.exceptions.api_exception_handler",
    "NUM_PROXIES": NUM_PROXIES,
    "URL_FORMAT_OVERRIDE": None,
    "PAGE_SIZE": 25,
}
THROTTLE_RATES = {
    "user": (600, 60),
    "login_ip": (5, 60),
    "login_email_fail": (10, 3600),
    "login_email_total_fail": (50, 3600),
    "refresh": (30, 60),
    "password_link_ip": (20, 3600),
    "password_reset_email": (3, 3600),
    "avatar": (120, 60),
    "attendance_scan": (10, 60),
}
MAX_CONCURRENT_DOWNLOADS = 3

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Corporate Management CRM API",
    "DESCRIPTION": "API внутренней CRM. Источник правды - docs/api-contract.md.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    "SERVE_AUTHENTICATION": [],
}

# --- Celery ---
CELERY_BROKER_URL = REDIS_BROKER_URL
CELERY_RESULT_BACKEND = None
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 3600}
CELERY_TIMEZONE = "UTC"
CELERY_TASK_ALWAYS_EAGER = False
CELERY_BEAT_SCHEDULE = {
    "send-deadline-reminders": {"task": "tasks.send_deadline_reminders", "schedule": crontab(minute="*/5")},
    "mark-overdue": {"task": "tasks.mark_overdue", "schedule": crontab(minute="*/5")},
    "send-event-reminders": {
        "task": "calendar_events.send_event_reminders",
        "schedule": crontab(minute="*/5"),
    },
    "notifications-cleanup": {"task": "notifications.cleanup", "schedule": crontab(hour=3, minute=0)},
    "cleanup-idempotency-keys": {
        "task": "common.cleanup_idempotency_keys",
        "schedule": crontab(hour=3, minute=10),
    },
    "flush-expired-tokens": {"task": "accounts.flush_expired_tokens", "schedule": crontab(hour=3, minute=20)},
    "timekeeping-recompute": {"task": "timekeeping.recompute_recent", "schedule": crontab(minute=7)},
    "timekeeping-missing-marks": {
        "task": "timekeeping.notify_missing_marks",
        "schedule": crontab(minute="*/5"),
    },
    "outbox-dispatch": {"task": "platform_events.dispatch", "schedule": crontab(minute="*")},
    "outbox-cleanup": {"task": "platform_events.cleanup", "schedule": crontab(hour=3, minute=30)},
    "finance-mark-overdue": {"task": "finance.mark_overdue", "schedule": crontab(hour=0, minute=15)},
    "workflow-deadlines": {"task": "workflow.check_deadlines", "schedule": crontab(minute="*/5")},
    "employees-process-due-offboarding": {
        "task": "employees.process_due_offboarding",
        "schedule": crontab(minute="*/30"),
    },
    "cleanup-orphan-files": {
        "task": "common.cleanup_orphan_files",
        "schedule": crontab(hour=4, minute=0, day_of_week="sunday"),
    },
}

# --- Outbox событий (ADR-006) ---
OUTBOX_MAX_ATTEMPTS = env.int("OUTBOX_MAX_ATTEMPTS", default=8)
OUTBOX_STUCK_AFTER_SECONDS = env.int("OUTBOX_STUCK_AFTER_SECONDS", default=300)

# --- Email ---
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="mailpit")
EMAIL_PORT = env.int("EMAIL_PORT", default=1025)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="crm@localhost")
# срок ссылок на установку пароля
PASSWORD_LINK_RESET_SECONDS = 60 * 60
PASSWORD_LINK_INVITE_SECONDS = 3 * 24 * 60 * 60
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}

ALLOWED_EXTENSIONS_DISPLAY_ORDER = [
    "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods",
    "txt", "csv", "rtf", "png", "jpg", "jpeg", "gif", "webp",
]  # fmt: skip

# --- Мониторинг (CORE-09): трекинг ошибок включается только при заданном SENTRY_DSN ---
SENTRY_DSN = env("SENTRY_DSN", default="")
SENTRY_ENVIRONMENT = env("SENTRY_ENVIRONMENT", default="production")
SENTRY_RELEASE = env("SENTRY_RELEASE", default="")
SENTRY_TRACES_SAMPLE_RATE = env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.0)

from apps.common.monitoring import init_sentry  # noqa: E402

init_sentry(
    dsn=SENTRY_DSN,
    environment=SENTRY_ENVIRONMENT,
    release=SENTRY_RELEASE,
    traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
)

# Финансы: пороги возвратов и скидок (значения владельцем не названы - ASSUMPTION, см. docs/handoff/reports/finance-refunds.md)
FINANCE_REFUND_DIRECTOR_THRESHOLD = Decimal(env("FINANCE_REFUND_DIRECTOR_THRESHOLD", default="50000"))  # сом
FINANCE_REFUND_PENALTY_PERCENT = Decimal(env("FINANCE_REFUND_PENALTY_PERCENT", default="0"))  # удержание
FINANCE_DISCOUNT_AUTO_PERCENT = Decimal(
    env("FINANCE_DISCOUNT_AUTO_PERCENT", default="10")
)  # без согласования
FINANCE_DISCOUNT_DIRECTOR_PERCENT = Decimal(
    env("FINANCE_DISCOUNT_DIRECTOR_PERCENT", default="30")
)  # + директор
