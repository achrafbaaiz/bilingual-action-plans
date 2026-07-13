"""Production settings."""

import os
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403


DEBUG = False


def _required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing required environment variable: {name}")
    return value


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _postgres_database(url: str) -> dict[str, str]:
    parsed = urlparse(url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ImproperlyConfigured("DATABASE_URL must use postgres:// or postgresql://")
    if not parsed.hostname or not parsed.path.strip("/"):
        raise ImproperlyConfigured("DATABASE_URL must include host and database name")

    database = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parsed.path.lstrip("/")),
        "HOST": parsed.hostname,
    }
    if parsed.username:
        database["USER"] = unquote(parsed.username)
    if parsed.password:
        database["PASSWORD"] = unquote(parsed.password)
    if parsed.port:
        database["PORT"] = str(parsed.port)
    return database


SECRET_KEY = _required_env("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = _split_csv(_required_env("DJANGO_ALLOWED_HOSTS"))
DATABASES = {"default": _postgres_database(_required_env("DATABASE_URL"))}

CSRF_TRUSTED_ORIGINS = _split_csv(
    os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", ""),
)
