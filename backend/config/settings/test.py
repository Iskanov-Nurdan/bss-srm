from .base import *  # noqa: F403
from .base import env

SECRET_KEY = env("DJANGO_SECRET_KEY", default="test-only-insecure-key")  # noqa: F811
DEBUG = False
ALLOWED_HOSTS = ["*"]
AUTH_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
CSRF_TRUSTED_ORIGINS = ["http://localhost:5173"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.memory.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = False
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

THROTTLE_RATES = {
    "user": (100000, 60),
    "login_ip": (100000, 60),
    "login_email_fail": (10, 3600),
    "login_email_total_fail": (50, 3600),
    "refresh": (100000, 60),
    "password_link_ip": (100000, 60),
    "password_reset_email": (3, 3600),
    "avatar": (100000, 60),
    "attendance_scan": (100000, 60),
}
SECURE_SSL_REDIRECT = False

# Отдельная Redis DB для тестов: conftest делает cache.clear()/flushdb() перед каждым тестом, и с общей db1
# `docker compose exec backend pytest` стирал кэш живого dev-стека (throttle-счётчики, ws-тикеты, grace refresh).
REDIS_CACHE_URL = f"{REDIS_URL}/15"  # noqa: F405
CACHES = {"default": {**CACHES["default"], "LOCATION": REDIS_CACHE_URL}}  # noqa: F405
