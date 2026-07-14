# Project Memory

## Repository

- Path: `/home/achraf/Stage/bilingual-action-plans`
- Branch: `main`
- Remote: `https://github.com/achrafbaaiz/bilingual-action-plans.git`
- Latest local commit: `ad2c5dc Add administration review workflow`

## Product

Django 5.2 application for bilingual yearly action-plan management in French
and Arabic. Core domains are accounts, departments, action plans, imports,
reports, dashboard, and AI-assisted generation.

French is the default locale. Arabic is supported with right-to-left layout
foundation.

## Runtime And Setup

Local development:

```bash
source .venv/bin/activate
python manage.py migrate
python manage.py seed_departments
python manage.py createsuperuser
python manage.py runserver
```

Visible routes:

- `/` renders the basic dashboard shell.
- `/admin/` renders Django admin.
- `/i18n/setlang/` handles language switching.

Production:

- Use `DJANGO_SETTINGS_MODULE=config.settings.prod`.
- Production database config is hard-coded to Django PostgreSQL backend.
- `POSTGRES_URL` is preferred; `DATABASE_URL` is fallback.
- URL query options are whitelisted to SSL-related keys only, so Supabase or
  Vercel metadata like `supa=...` is ignored before psycopg connects.
- Required deployment variables include `DJANGO_SECRET_KEY`,
  `DJANGO_ALLOWED_HOSTS`, and `POSTGRES_URL` or `DATABASE_URL`.

## Implemented Scope

Completed through GitHub project task 34 locally.

Last Done task:

- 34. `[M6] Add administration review workflow`

Next Todo task:

- 35. `[M6] Add comments and observations`

## Key Implemented Features

- Split Django settings for development and production.
- Environment configuration with safe local defaults.
- Custom `User` model with roles:
  - `ADMIN`
  - `DIRECTION_MANAGER`
  - `CONTRIBUTOR`
  - `VIEWER`
- Department model with five canonical directions and idempotent
  `seed_departments`.
- Department-scoped permissions and admin/manager access helpers.
- Action plan models:
  - `PlanYear`
  - `ActionPlan`
  - `ActionItem`
  - `Indicator`
- Workflow services:
  - submit
  - validate
  - return
  - archive
- Submission validation rules for required items, progress, forecasts, and
  indicators.
- French and Arabic gettext catalogs and compiled `.mo` files.
- POST-based language switcher.
- Base dashboard layout with `lang` and `dir` document attributes.
- RTL CSS foundation for Arabic.

## Excel Import Work

Files:

- `docs/excel_mapping.md`
- `apps/imports/mapping.py`
- `apps/imports/parser.py`
- `apps/imports/validation.py`
- Fixtures:
  - `apps/imports/tests/fixtures/french_action_plan.xlsx`
  - `apps/imports/tests/fixtures/arabic_action_plan.xlsx`

Supported sheets:

- French:
  - `Bilan N-1`
  - `Avancement N`
  - `Projet N+1`
- Arabic:
  - `حصيلة N-1`
  - `تتبع N`
  - `مشروع N+1`

Importer capabilities:

- Versioned mapping: `2026.07`
- Header-based parsing for French and Arabic workbooks.
- Previous-year bilan rows.
- Current-year advancement rows.
- Next-year project rows and indicator fields.
- Merged cells and repeated objective carry-forward.
- Row-level validation errors with row number, field, and message.

## M6 Workflow Work

Completed tasks 31-34:

- Deterministic next-year project plan generation from incomplete previous and
  current action data.
- Department-scoped action item create, update, and delete services.
- Workflow action facade for submit, validate, return, and archive actions.
- Administration review helpers for listing submitted plans and recording
  validate/return decisions.

## Tests

Most recent full verification before push:

```bash
.venv/bin/python manage.py test
.venv/bin/python manage.py makemigrations --check
DJANGO_SETTINGS_MODULE=config.settings.prod \
DJANGO_SECRET_KEY=dummy-secret-key \
DJANGO_ALLOWED_HOSTS=example.com \
POSTGRES_URL='postgres://user:pass@aws-0-us-east-1.pooler.supabase.com:6543/postgres?sslmode=require&supa=base-pooler.x' \
.venv/bin/python manage.py check
```

Result:

- 99 tests passed.
- No missing migrations.
- Production Supabase-style URL check passed.

## Notes For Next Work

- Continue from task 35.
- Commit each task separately.
- Mark each GitHub project item Done after verification.
- Push after task batches when requested.
