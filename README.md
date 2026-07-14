# Bilingual Yearly Action Plans

Django application for managing yearly action plans in French and Arabic. The
platform is organized around departments, plan years, action plans, imports,
reports, dashboards, and AI-assisted drafting.

French is the default language. Arabic is supported as a first-class locale,
including future right-to-left interface work.

## Requirements

- Python 3.13
- Django 5.2
- SQLite for local development
- PostgreSQL for production deployments

## Local Setup

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create a local environment file if you need to override defaults:

```bash
cp .env.example .env
```

Run the database migrations:

```bash
python manage.py migrate
```

Seed the canonical departments once the departments task is available:

```bash
python manage.py seed_departments
```

Run the development server:

```bash
python manage.py runserver
```

The application uses `config.settings.dev` by default and serves locally at
`http://127.0.0.1:8000/`.

## Verification

Run the baseline checks before committing:

```bash
python manage.py check
python manage.py makemigrations --check
python manage.py test
```

Production settings require environment variables:

```bash
DJANGO_SETTINGS_MODULE=config.settings.prod \
DJANGO_SECRET_KEY=change-me \
DJANGO_ALLOWED_HOSTS=example.com \
DATABASE_URL=postgres://user:pass@localhost:5432/bilingual_action_plans \
python manage.py check
```

On Vercel, `POSTGRES_URL` is also supported for Supabase/Postgres
deployments.

See `docs/deployment.md` for the production release, backup, rollback, and
smoke-check runbook.

## Architecture

Project settings and deployment entry points live in `config/`.
Project-owned Django apps live in `apps/`:

- `accounts`: users, roles, and account administration.
- `departments`: directions, department scope, and department permissions.
- `actionplans`: plan years, action plans, action items, indicators, and
  workflow rules.
- `imports`: Excel workbook ingestion and row-level diagnostics.
- `reports`: read-side reports and exports.
- `dashboard`: operational landing pages and summary widgets.
- `ai_generation`: AI-assisted draft generation and review safeguards.

See `apps/README.md` for domain ownership boundaries.

## Settings

Use `DJANGO_SETTINGS_MODULE=config.settings.dev` for local work and
`DJANGO_SETTINGS_MODULE=config.settings.prod` for deployments. See
`config/settings/README.md` for required production variables.

## Contribution Notes

- Keep domain code inside the owning app.
- Add migrations for every model change.
- Wrap user-facing strings with Django translation utilities.
- Preserve French and Arabic behavior when adding UI or validation messages.
- Do not commit `.env`, `db.sqlite3`, virtual environments, generated static
  files, or real credentials.

## Security

Production secrets must come from environment variables. Never commit real
secret keys, tokens, production database URLs, or private hostnames. Keep
`DEBUG=False` in production and preserve Django's built-in CSRF,
authentication, and template escaping protections.
