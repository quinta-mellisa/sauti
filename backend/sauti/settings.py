"""Sauti settings. Everything secret or machine-specific comes from backend/.env (git-ignored)."""
import os
from pathlib import Path

from dotenv import load_dotenv

from apps.console.connection import load_into_env

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
load_into_env()   # BC connection saved in the console wins over .env


def env(name, default=""):
    return os.environ.get(name, default)


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-change-me")
DEBUG = env("DJANGO_DEBUG", "true").lower() == "true"
ALLOWED_HOSTS = [h for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]

INSTALLED_APPS = [
    "daphne",  # ASGI server: needed for WebSockets later
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "channels",
    "django_q",
    "apps.core",
    "apps.llm",
    "apps.nlu",
    "apps.tools",
    "apps.agents",
    "apps.approvals",
    "apps.audit",
    "apps.scheduler",
    "apps.speech",
    "apps.widget",
    "apps.evals",
    "apps.console",
]

MIDDLEWARE = [
    "apps.widget.security.SecurityMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "sauti.urls"
ASGI_APPLICATION = "sauti.asgi.application"
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}  # dev only

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

# Sauti has its OWN Postgres (docker-compose.yml, host port 5435). DB_ENGINE=sqlite is for quick tests only.
if env("DB_ENGINE", "postgres") == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME", "sauti"),
        "USER": env("DB_USER", "sauti"),
        "PASSWORD": env("DB_PASSWORD", ""),
        "HOST": env("DB_HOST", "localhost"),
        "PORT": env("DB_PORT", "5435"),
    }}

LANGUAGE_CODE = "en"
TIME_ZONE = "Africa/Nairobi"
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],  # identity comes from the portal token (Step 8), not sessions
    "DEFAULT_PERMISSION_CLASSES": [],
}

# --- AI server (Azure VM over Tailscale). Models never run on this laptop. ---
OLLAMA_BASE_URL = env("OLLAMA_BASE_URL", "http://sauti-ai:11434")
STT_BASE_URL = env("STT_BASE_URL", "")
UNDERSTANDING_MODEL = env("UNDERSTANDING_MODEL", "afriqueqwen3.5-4b-instruct")
AGENT_MODEL = env("AGENT_MODEL", "qwen3.5:9b")

Q_CLUSTER = {"name": "sauti", "orm": "default", "timeout": 120, "retry": 180}

# --- Business Central (tools) ---
# Standard BC API (purchase orders). Same server/company as the Sauti API, different path.
BC_STANDARD_API_URL = env("BC_STANDARD_API_URL", "http://localhost:7048/BC280/api/v2.0")
# Local currency label shown next to amounts (BC reports amounts in LCY). Set it in .env, not in code.
BC_LOCAL_CURRENCY = env("BC_LOCAL_CURRENCY", "")

# Sauti's own public origin: the panel iframe runs here, and talks to Sauti from this origin. The EMBEDDING page's
# origin is checked separately (frame-ancestors + host_origin), so only registered pages can host the panel.
SAUTI_PUBLIC_ORIGIN = env("SAUTI_PUBLIC_ORIGIN", "http://localhost:8765")
WIDGET_DIST = BASE_DIR / "widget_dist"   # built panel (cd panel && npm run build)
