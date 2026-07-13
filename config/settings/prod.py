"""Production settings."""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403


def production_database_config():
    database_url = env("POSTGRES_URL", default=None) or env("DATABASE_URL")  # noqa: F405
    database_config = env.db_url_config(database_url)  # noqa: F405
    if database_config["ENGINE"] != "django.db.backends.postgresql":
        raise ImproperlyConfigured(
            "config.settings.prod requires POSTGRES_URL or DATABASE_URL to use "
            "postgres:// or postgresql://."
        )

    # Supabase/Vercel may append provider metadata that is not a libpq option.
    # Passing it through causes psycopg to fail with invalid connection option.
    database_config.get("OPTIONS", {}).pop("supa", None)
    return database_config


DEBUG = False

SECRET_KEY = env("DJANGO_SECRET_KEY")  # noqa: F405
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")  # noqa: F405
DATABASES = {"default": production_database_config()}
CSRF_TRUSTED_ORIGINS = env.list(  # noqa: F405
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    default=[],
)
