# Settings Modules

Use `config.settings.dev` for local development. `manage.py`, `config/wsgi.py`,
and `config/asgi.py` default to the development settings so a fresh checkout
can run with SQLite.

Use `config.settings.prod` for deployment:

```bash
DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py check
```

Production settings require these environment variables:

- `DJANGO_SECRET_KEY`: the deployment secret key.
- `DJANGO_ALLOWED_HOSTS`: comma-separated host names accepted by Django.
- `DATABASE_URL`: PostgreSQL connection URL using `postgres://` or
  `postgresql://`.

Optional production variables:

- `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated trusted HTTPS origins for
  cross-origin form posts.
