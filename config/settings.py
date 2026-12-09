"""Django settings for ManageOPD backend."""

import os
from datetime import timedelta
from pathlib import Path

from config.aws_secrets import get_secret, load_aws_secrets

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


def load_local_env() -> None:
    """Load environment variables from a local .env file when present."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_local_env()
# Deployed environments keep their configuration in AWS Secrets Manager (USE_AWS_SECRETS=True in the
# .env, together with AWS_SECRETS_NAME and AWS_REGION_NAME). get_secret() reads the AWS payload first and
# falls back to the environment / .env, so a laptop with USE_AWS_SECRETS unset behaves as before.
load_aws_secrets()

SECRET_KEY = get_secret("DJANGO_SECRET_KEY", "dev-only-secret-key")
DEBUG = get_secret("DJANGO_DEBUG", True, cast=bool)
ALLOWED_HOSTS = ["*"] if DEBUG else get_secret("DJANGO_ALLOWED_HOSTS", ["localhost", "127.0.0.1"], cast=list)
ENVIRONMENT = get_secret("DJANGO_ENV", "development")

if not DEBUG:
    required = {"DJANGO_SECRET_KEY": SECRET_KEY, "DJANGO_ALLOWED_HOSTS": get_secret("DJANGO_ALLOWED_HOSTS", "")}
    missing = [name for name, value in required.items() if not value or value == "dev-only-secret-key"]
    if missing:
        raise RuntimeError(f"Production configuration missing: {', '.join(missing)}")
    if any(host in {"*", "localhost", "127.0.0.1"} for host in ALLOWED_HOSTS):
        raise RuntimeError("Production DJANGO_ALLOWED_HOSTS must contain explicit public hosts only.")


# Application definition

INSTALLED_APPS = [
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    "django.contrib.postgres",  # full-text search for the knowledge base
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "channels",
    "corsheaders",
    "django_celery_beat",
    "django_filters",
    "common",
    "clinics",
    "accounts",
    "audit",
    "subscriptions",
    "leads",
    "reports",
    "patients",
    "doctors",
    "appointments",
    "queue_mgmt",
    "ai_agent",
    "followups",
    "clinical",
    "platform_admin",
    "web_widgets",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "common.middleware.CurrentUserMiddleware",
    "clinics.middleware.ClinicContextMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


# Database
# https://docs.djangoproject.com/en/5.0/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": get_secret("DB_ENGINE", "django.db.backends.postgresql"),
        "NAME": get_secret("DB_NAME", "manageopd"),
        "USER": get_secret("DB_USER", "postgres"),
        "PASSWORD": get_secret("DB_PASSWORD", "postgres"),
        "HOST": get_secret("DB_HOST", "127.0.0.1"),
        "PORT": get_secret("DB_PORT", "5432"),
        "CONN_MAX_AGE": get_secret("DB_CONN_MAX_AGE", 60, cast=int),
        "OPTIONS": {
            "sslmode": get_secret("DB_SSLMODE", "prefer"),
        },
    }
}


# Password validation
# https://docs.djangoproject.com/en/5.0/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.0/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Kolkata"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.0/howto/static-files/

STATIC_URL = "static/"
MEDIA_URL = get_secret("MEDIA_URL", "/media/")
MEDIA_ROOT = BASE_DIR / get_secret("MEDIA_ROOT", "media")


# Default primary key field type
# https://docs.djangoproject.com/en/5.0/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
SITE_ID = 1

FRONTEND_URL = get_secret("FRONTEND_URL", "http://localhost:5173")

CSRF_TRUSTED_ORIGINS = get_secret("CSRF_TRUSTED_ORIGINS", ["http://localhost:5173", "http://127.0.0.1:5173"], cast=list)
CORS_ALLOWED_ORIGINS = get_secret("CORS_ALLOWED_ORIGINS", ["http://localhost:5173", "http://127.0.0.1:5173"], cast=list)
if DEBUG:
    # Vite picks the next free port (5174, 5175, ...) when 5173 is taken; allow any local dev port.
    CORS_ALLOWED_ORIGIN_REGEXES = [r"^http://(localhost|127\.0\.0\.1):\d+$"]
    CSRF_TRUSTED_ORIGINS += [
        f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (4173, 5173, 5174, 5175, 5176)
    ] + ["https://*.devtunnels.ms"]  # demoing the dev server through a VS Code / devtunnel
CORS_ALLOW_CREDENTIALS = True
# The website widget's anonymous endpoints answer with their own per-widget CORS headers
# (web_widgets.utils.apply_widget_cors); the global rules, which allow cookies, must not cover them.
CORS_URLS_REGEX = r"^/(?!api/v1/widgets/public/).*$"
from corsheaders.defaults import default_headers
CORS_ALLOW_HEADERS = list(default_headers) + [
    "x-active-clinic-id",
    # Platform staff's read-only "View as hospital" (clinics.context.VIEW_AS_HEADER); the browser drops it cross-site otherwise.
    "x-view-as-hospital",
]
if not DEBUG and (not CORS_ALLOWED_ORIGINS or any(not origin.startswith("https://") for origin in CORS_ALLOWED_ORIGINS)):
    raise RuntimeError("Production CORS_ALLOWED_ORIGINS must contain explicit HTTPS origins.")

SECURE_SSL_REDIRECT = not DEBUG
# HTTPS ends at the load balancer / nginx, which forwards plain HTTP and says so in X-Forwarded-Proto.
# Without this Django sees every request as HTTP and SECURE_SSL_REDIRECT redirects forever. The proxy must
# set this header itself (overwriting any value from the client).
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
# When the frontend and the API are on different subdomains (clinic.example.com and clinic-api.example.com),
# the frontend's JavaScript must be able to read the csrftoken cookie to send it back: set this to the shared
# parent domain, e.g. ".example.com". Leave unset when both are served from one domain.
CSRF_COOKIE_DOMAIN = get_secret("CSRF_COOKIE_DOMAIN", "") or None
SECURE_HSTS_SECONDS = 31_536_000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "accounts.authentication.CookieJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "accounts.permissions.AuthenticatedAndVerified",
    ),
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "30/min",
        "user": "1000/min",
        "signup": "30/hour",
        "login": "30/hour",
        "invite": "20/hour",
        "password_reset": "30/hour",
        "leads": "10/hour",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

AUTH_COOKIE_ACCESS = "mvx_access"
AUTH_COOKIE_REFRESH = "mvx_refresh"
AUTH_COOKIE_SECURE = not DEBUG
AUTH_COOKIE_HTTP_ONLY = True
AUTH_COOKIE_SAMESITE = "Lax"

CELERY_BROKER_URL = get_secret("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = get_secret("CELERY_RESULT_BACKEND", "redis://127.0.0.1:6379/1")

# The in-memory layer only works within one process, so events sent from Celery workers
# never reach browsers. Set CHANNEL_LAYER=redis in development to get them.
if DEBUG and get_secret("CHANNEL_LAYER", "memory") != "redis":
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
        },
    }
else:
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {
                # redis-py 8 defaults socket_timeout to 5s, equal to channels_redis' 5s blocking
                # BZPOPMIN, so idle websockets crash with "Timeout reading" (close code 1011).
                "hosts": [{"address": get_secret("REDIS_URL", "redis://127.0.0.1:6379/2"), "socket_timeout": 15}],
            },
        },
    }

CELERY_TASK_ALWAYS_EAGER = get_secret("CELERY_TASK_ALWAYS_EAGER", False, cast=bool)
CELERY_TASK_TIME_LIMIT = get_secret("CELERY_TASK_TIME_LIMIT", 300, cast=int)
CELERY_TASK_SOFT_TIME_LIMIT = get_secret("CELERY_TASK_SOFT_TIME_LIMIT", 240, cast=int)
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# Tasks are queued from web requests: fail fast when Redis is down instead of hanging the request.
CELERY_BROKER_CONNECTION_TIMEOUT = 3
CELERY_TASK_PUBLISH_RETRY_POLICY = {"max_retries": 2, "interval_start": 0, "interval_step": 0.5, "interval_max": 1}
CELERY_BROKER_TRANSPORT_OPTIONS = {"socket_connect_timeout": 3, "socket_timeout": 5}
CELERY_REDIS_SOCKET_CONNECT_TIMEOUT = 3
CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS = {
    "retry_policy": {"max_retries": 2, "interval_start": 0, "interval_step": 0.5, "interval_max": 1},
}
CELERY_RESULT_EXPIRES = get_secret("CELERY_RESULT_EXPIRES", 24 * 60 * 60, cast=int)
CELERY_BEAT_SCHEDULE_FILENAME = str(BASE_DIR / ".celery" / "celerybeat-schedule")
(BASE_DIR / ".celery").mkdir(exist_ok=True)  # beat cannot create it, and fails on a fresh checkout

EMAIL_BACKEND = get_secret("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = get_secret("EMAIL_HOST", "")
EMAIL_PORT = get_secret("EMAIL_PORT", 587, cast=int)
EMAIL_HOST_USER = get_secret("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = get_secret("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = get_secret("EMAIL_USE_TLS", True, cast=bool)
DEFAULT_FROM_EMAIL = get_secret("DEFAULT_FROM_EMAIL", "noreply@manageopd.local")
# Where "Talk to us" enquiries from the Slot website are emailed.
LEAD_NOTIFY_EMAIL = get_secret("LEAD_NOTIFY_EMAIL", "info@heykoala.ai")
# Copied on each enquiry: one address, or several separated by commas. Empty for none.
LEAD_NOTIFY_CC = [a.strip() for a in get_secret("LEAD_NOTIFY_CC", "invictronlife@gmail.com").split(",") if a.strip()]

# Feature flags
# NOTE: ENABLE_SRS_V03_AI_FIRST is reserved for a future AI-first pre-screening intake flow
# (SRS v0.3). Setting it to "1" currently has NO effect — no code path branches on this value.
# Do not enable it expecting changed behaviour. Remove this comment when the flag is wired up.
ENABLE_SRS_V03_AI_FIRST = get_secret("ENABLE_SRS_V03_AI_FIRST", False, cast=bool)
VOICE_AGENT_ESCALATION_POLICY = get_secret("VOICE_AGENT_ESCALATION_POLICY", "conservative")

# Rock8 Configuration
ROCK8_API_KEY = get_secret("ROCK8_API_KEY", "")
ROCK8_WEBHOOK_SECRET = get_secret("ROCK8_WEBHOOK_SECRET", "")
# Outbound calls (reminder and feedback calls): the voice worker places them through this SIP trunk.
VOICE_WORKER_URL = get_secret("VOICE_WORKER_URL", "https://worker.heykoala.ai")
ROCK8_SIP_TRUNK_ID = get_secret("ROCK8_SIP_TRUNK_ID", "")
# The hospital number's inbound registration at the worker (from POST /inbound/configure), so that the
# number's audio settings (noise cancellation, recording notice) can be updated from the app.
ROCK8_INBOUND_TRUNK_ID = get_secret("ROCK8_INBOUND_TRUNK_ID", "")
ROCK8_INBOUND_RULE_ID = get_secret("ROCK8_INBOUND_RULE_ID", "")
# This backend's public address (e.g. a tunnel), which the voice worker calls back for the call's script.
# Calls placed from the app use the address the request came in on; scheduled calls need this.
PUBLIC_BASE_URL = get_secret("PUBLIC_BASE_URL", "")

# Website voice widget (web_widgets).
# LIVEKIT_URL: where browsers connect for a call (Test call and widget).
# WIDGET_BUNDLE_URL: where widget.js is served; empty = the frontend's /widget/widget.js.
# WIDGETS_PUBLIC_ENABLED: switch for the anonymous widget endpoints.
# WIDGET_CALLS_REQUIRE_CREDITS: refuse new widget calls when the hospital has no credits left
#   (phone calls are always answered; a public website button is easier to abuse).
LIVEKIT_URL = get_secret("LIVEKIT_URL", "wss://vx.heykoala.ai")
WIDGET_BUNDLE_URL = get_secret("WIDGET_BUNDLE_URL", "")
WIDGETS_PUBLIC_ENABLED = str(get_secret("WIDGETS_PUBLIC_ENABLED", "1")).lower() in ("1", "true", "yes")
WIDGET_CALLS_REQUIRE_CREDITS = str(get_secret("WIDGET_CALLS_REQUIRE_CREDITS", "0")).lower() in ("1", "true", "yes")

# Caller sentiment for calls whose provider sends no analysis (the clinic number, the Test call): an
# OpenAI-compatible chat model rates the transcript. Off while SENTIMENT_API_KEY is empty. Point
# SENTIMENT_API_BASE at another OpenAI-compatible endpoint (e.g. Gemini's) to use that provider.
SENTIMENT_API_KEY = get_secret("SENTIMENT_API_KEY", "")
SENTIMENT_API_BASE = get_secret("SENTIMENT_API_BASE", "https://api.openai.com/v1")
SENTIMENT_MODEL = get_secret("SENTIMENT_MODEL", "gpt-4o-mini")

# Longest AI receptionist instructions the settings page accepts. A setting, so it can be raised without a
# release; it stays well inside what the voice models read per turn.
AGENT_PROMPT_MAX_CHARS = get_secret("AGENT_PROMPT_MAX_CHARS", 100000, cast=int)

# Plivo telephony: buying clinic phone numbers and routing them to the voice agent's SIP app.
PLIVO_AUTH_ID = get_secret("PLIVO_AUTH_ID", "")
PLIVO_AUTH_TOKEN = get_secret("PLIVO_AUTH_TOKEN", "")
PLIVO_APP_ID = get_secret("PLIVO_APP_ID", "")

# WhatsApp Cloud API Configuration (messages are mocked when token/phone id are unset)
WHATSAPP_API_TOKEN = get_secret("WHATSAPP_API_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = get_secret("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_WEBHOOK_VERIFY_TOKEN = get_secret("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "")
WHATSAPP_APP_SECRET = get_secret("WHATSAPP_APP_SECRET", "")
# Webhook that sends a patient their appointment confirmation on WhatsApp (the voice agent's
# send_whatsapp_confirmation tool). The tool is not offered to the agent when this is unset.
WHATSAPP_CONFIRMATION_WEBHOOK_URL = get_secret("WHATSAPP_CONFIRMATION_WEBHOOK_URL", "")

# Razorpay Configuration
RAZORPAY_KEY_ID = get_secret("RAZORPAY_KEY_ID", "rzp_test_placeholder")
RAZORPAY_KEY_SECRET = get_secret("RAZORPAY_KEY_SECRET", "rzp_secret_placeholder")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"structured": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "structured"}},
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
    "root": {"handlers": ["console"], "level": get_secret("LOG_LEVEL", "INFO")},
}
