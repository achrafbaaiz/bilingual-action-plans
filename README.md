# Bilingual Yearly Action Plans

Django application for institutional operational monitoring and yearly action
plans in French and Arabic. It replaces shared Excel tracking with scoped
department workspaces, approval workflows, live indicators, notifications,
exports, and an audit history.

French is the default language. Arabic is supported as a first-class locale
with right-to-left layouts and localized report output.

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

Seed the four institutional directions:

```bash
python manage.py seed_departments
```

For an immediately usable local demonstration, create representative users,
actions, metrics, and a pending research-budget approval:

```bash
python manage.py seed_demo --password 'Demo-2026!'
```

Run the development server:

```bash
python manage.py runserver
```

The application uses `config.settings.dev` by default and serves locally at
`http://127.0.0.1:8000/`. Sign in with `admin_demo` for the global view,
`secretariat_demo` for approvals, or one of `etudes_demo`, `recherche_demo`,
and `formation_demo` for a direction workspace. All demo accounts use the
password passed to `seed_demo`.

## Product Workspaces

- Direction des Etudes: enrollment, academic calendar, pedagogical
  validation, grades, and results.
- Direction de la Recherche: research funding, project milestones, PhD
  tracking, and scientific publications.
- Direction de la Formation Continue: trainee registration, partnerships,
  programs, and billing.
- Secretariat General: approvals, budgets, HR, facilities, and global
  oversight.

Direction managers can consult the records of all four directions but can only
create or modify actions owned by their assigned direction. Contributors and
viewers remain limited to their own direction, while global administrators
retain institution-wide oversight. Approval requests notify the Secretariat
General, and creates, edits, submissions, returns, validations, approvals, and
rejections are written to the audit history.

The sidebar uses the institution logo and keeps the current workspace visibly
selected. The **Reports** entry opens `/reports/`, where one selector lists the
available **Bilan**, **Plan d'action**, and **Programmation** documents with
their real calendar years. Opening a document shows one institutional table
containing every direction visible to the signed-in user. The preview can be
printed or saved as PDF without charts, report cards, or separate pages per
direction.

The dashboard and action register expose every planning cycle through a compact
segmented button control: **Bilan**, **Current tracking**, and **Programming**. The real
calendar years are calculated from the chosen reference year, and each period
shows its action count and average progress. Opening **New action** from a
period preselects that year, while back/cancel navigation preserves the same
context.

Action entry is not tied to preconfigured cycles. Authorized users can type a
future reference year directly; the corresponding planning cycle is created
when the first action is saved. Closed historical years remain read-only.

The operational interface is responsive and uses an off-canvas mobile menu,
compact period buttons, adaptive action fields, searchable and paginated
records, mobile-friendly action rows, confirmation prompts for workflow
decisions, and visible loading feedback for longer operations.

## Main Workflow

1. A department manager or contributor enters the reference year and chooses
   **Bilan**, **Current tracking**, or **Programming**, then records its objective,
   optional date, ordered measures and progress, observations, and the
   period-specific description, realization, forecast, or indicator fields.
2. Department users update progress and achieved indicator values throughout
   the cycle. Their dashboard immediately reflects scoped totals, overdue work,
   category distribution, and indicator progress.
3. Plans move from draft to submitted, then to validated or returned. Actions
   that need an institutional decision can be sent separately to the approval
   queue. Submitted or validated plans are read-only; the action form names the
   locked period and status before data entry is completed.
4. Secretariat General reviewers approve or reject requests. The requester is
   notified and the decision is recorded in the audit history.
5. Authorized users validate/import Excel data, choose an annual institutional
   document, then preview and print its consolidated table.

The operational pages are `/`, `/actions/`, `/actions/approvals/`,
`/actions/audit/`, `/actions/notifications/`, `/imports/`, and `/reports/`.
Django administration remains available at `/admin/` for master-data and user
administration.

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
