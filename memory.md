# Project Memory

## Repository

- Path: `/home/achraf/Stage/bilingual-action-plans`
- Branch: `main`
- Remote: `https://github.com/achrafbaaiz/bilingual-action-plans.git`
- Latest local commit: `3eec6c9 Export dashboard summary`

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
- `/dashboard/export.csv` downloads a login-protected dashboard CSV summary.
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

Completed through GitHub project task 40 locally.

Last Done task:

- 40. `[M7] Export dashboard summary`

Next Todo task:

- 41. Check the GitHub project for the next item.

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
- Department-scoped action item editing services.
- Plan comments and observations workflow with resolvable comments.
- Submission validation rules for required items, progress, forecasts, and
  indicators.
- Dashboard metrics:
  - completion by department
  - completion by year
  - actions by workflow status
  - late or blocked actions
- CSV dashboard summary export, scoped to the signed-in user's department
  access.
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

Completed tasks 31-35:

- Deterministic next-year project plan generation from incomplete previous and
  current action data.
- Department-scoped action item create, update, and delete services.
- Workflow action facade for submit, validate, return, and archive actions.
- Administration review helpers for listing submitted plans and recording
  validate/return decisions.
- Plan comment helpers for adding, viewing, and resolving observations within
  department permissions.

## M7 Dashboard Work

Completed tasks 36-40:

- Completion by department.
- Completion by planning year slice.
- Actions by workflow status.
- Late or blocked actions. Late means a past deadline with progress below
  100%; blocked means the observations field contains a supported blocker term
  in French, English, or Arabic.
- Login-protected CSV export at `/dashboard/export.csv`.

## Tests

Most recent full verification:

```bash
.venv/bin/python manage.py test
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check
git diff --check
```

Result:

- 133 tests passed.
- Django system check passed.
- No missing migrations.
- Whitespace check passed.
- `compilemessages` could not run because system `msgfmt` is not installed;
  the French and Arabic `.mo` files were compiled with a small in-place Python
  compiler for these simple catalogs.

## Notes For Next Work

- Continue from task 41.
- Commit each task separately.
- Mark each GitHub project item Done after verification.
- Push after task batches when requested.
