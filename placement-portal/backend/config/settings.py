import os
import secrets
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR.parent / ".env"

# First run: create .env with random secrets. Django and Node both read this file.
if not ENV_FILE.exists():
    ENV_FILE.write_text(
        f"DJANGO_SECRET_KEY={secrets.token_urlsafe(48)}\n"
        f"JWT_SECRET={secrets.token_urlsafe(48)}\n"
        f"INTERNAL_KEY={secrets.token_urlsafe(32)}\n"
    )
for line in ENV_FILE.read_text().splitlines():
    if "=" in line and not line.startswith("#"):
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.getenv("DJANGO_DEBUG") == "1"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "portal",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = False

# SQLite by default. For PostgreSQL set in .env:
#   DATABASE_URL=postgresql://user:password@localhost:5432/placement
url = os.getenv("DATABASE_URL")
if url:
    db = urlparse(url)
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql", "NAME": db.path.lstrip("/"),
        "USER": unquote(db.username or ""), "PASSWORD": unquote(db.password or ""),
        "HOST": db.hostname or "", "PORT": db.port or "",
        # e.g. ?sslmode=require for externally hosted databases
        "OPTIONS": {k: v[0] for k, v in parse_qs(db.query).items()},
    }}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

AUTH_USER_MODEL = "portal.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TIME_ZONE = "Asia/Kolkata"
USE_TZ = True

FILE_UPLOAD_MAX_MEMORY_SIZE = 3 * 1024 * 1024

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_RATES": {"auth": "30/min"},
    "NUM_PROXIES": 1,  # Node sits in front of Django
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=12),
    "SIGNING_KEY": os.environ["JWT_SECRET"],
}

REALTIME_URL = os.getenv("REALTIME_URL", "http://127.0.0.1:4000")
INTERNAL_KEY = os.environ["INTERNAL_KEY"]
