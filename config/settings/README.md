# Settings Modules

Use `config.settings.dev` for local development. `manage.py`, `config/wsgi.py`,
and `config/asgi.py` default to the development settings so a fresh checkout
can run with SQLite. Local overrides can be placed in `.env`; see
`.env.example` for safe sample values.

Use `config.settings.prod` for deployment:

```bash
DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py check
```

Production settings require these environment variables:

- `DJANGO_SECRET_KEY`: the deployment secret key.
- `DJANGO_ALLOWED_HOSTS`: comma-separated host names accepted by Django.
- `POSTGRES_URL` or `DATABASE_URL`: PostgreSQL connection URL using
  `postgres://` or `postgresql://`. Production startup fails if this points to
  SQLite or any non-PostgreSQL backend.
- `DJANGO_DEBUG`: should be unset or `False` in production.

Optional production variables:

- `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated trusted HTTPS origins for
  cross-origin form posts.
- `AI_GENERATION_PROVIDER`: defaults to `disabled`. A real provider must be
  enabled explicitly in deployment configuration.
- `AI_PROVIDER_API_KEY`: API credential for a future real AI provider. Keep this
  empty in source-controlled files and set it only in deployment secrets.
- `AI_PROVIDER_TIMEOUT_SECONDS`: request timeout boundary for future provider
  clients.

AI prompts, API keys, authorization headers, and token-like fields are redacted
from application-owned AI logs by `RedactAISecretsFilter`. Do not log raw
provider requests or responses outside `apps.ai_generation`.
