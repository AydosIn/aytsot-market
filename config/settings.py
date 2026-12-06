"""Demo marketplace settings.

One codebase can run as several "marketplaces" side by side: each instance
reads its name, colour and database from environment variables.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# --- Which marketplace this instance pretends to be -------------------------
MARKET_NAME = os.environ.get("MARKET_NAME", "Bozor")
MARKET_SLUG = os.environ.get("MARKET_SLUG", MARKET_NAME.lower())
MARKET_ACCENT = os.environ.get("MARKET_ACCENT", "#7000ff")
DEMO_TOKEN = os.environ.get("DEMO_TOKEN", f"demo-{MARKET_SLUG}-token")
# Optional: lets the marketplace message the seller in Telegram on a new order.
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
# Optional: public base URL (https://...) used in links returned by the API.
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")

ON_VERCEL = bool(os.environ.get("VERCEL"))

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-change-me-for-hackathon-demo")
# Debug pages are on locally and off on Vercel (they would expose settings publicly).
DEBUG = os.environ.get("DEBUG", "0" if ON_VERCEL else "1") == "1"
# /demo/reset/?key=<RESET_KEY> wipes and reloads the sample data. Disabled when unset.
RESET_KEY = os.environ.get("RESET_KEY", "")
ALLOWED_HOSTS = ["*"]
CSRF_TRUSTED_ORIGINS = [
    "https://*.up.railway.app",
    "https://*.onrender.com",
    "https://*.ngrok-free.app",
    "https://*.ngrok.app",
    "https://*.trycloudflare.com",
    "https://*.vercel.app",
] + [o for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "market",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "market.setup.EnsureDataMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "market.i18n.LanguageMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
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
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "market.context.market",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Postgres when the host provides one (Vercel + Neon/Supabase set DATABASE_URL or
# POSTGRES_URL); a local SQLite file otherwise.
def _find_database_url():
    """DATABASE_URL or POSTGRES_URL; else any env var holding a postgres:// URL
    (Vercel adds a prefix to the names when one is set while connecting the database)."""
    for key in ("DATABASE_URL", "POSTGRES_URL"):
        if os.environ.get(key):
            return os.environ[key]
    found = sorted(
        (("UNPOOLED" in k or "NON_POOLING" in k), k)  # prefer the pooled URL
        for k, v in os.environ.items()
        if k.endswith("_URL") and v.startswith(("postgres://", "postgresql://"))
    )
    return os.environ[found[0][1]] if found else ""


DATABASE_URL = _find_database_url()
if DATABASE_URL:
    import dj_database_url

    DATABASES = {"default": dj_database_url.parse(DATABASE_URL, conn_max_age=0)}
    # Neon/Supabase pooled URLs go through PgBouncer in transaction mode.
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("DB_PATH", str(BASE_DIR / f"db-{MARKET_SLUG}.sqlite3")),
        }
    }

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    # Photos live in the database (see market/storage.py): works on Vercel too.
    "default": {"BACKEND": "market.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", str(BASE_DIR / f"media-{MARKET_SLUG}")))
DATA_UPLOAD_MAX_MEMORY_SIZE = 15 * 1024 * 1024  # base64 photos can be large (Vercel caps requests at 4.5 MB)
FILE_UPLOAD_MAX_MEMORY_SIZE = 15 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
