# Project Memory

## Repository

- Path: `/home/achraf/Stage/bilingual-action-plans`
- Branch: `main`
- Remote: `https://github.com/achrafbaaiz/bilingual-action-plans.git`
- Latest completed task commit: `803f7a2 Add AI provider abstraction`
- Latest support fix commit: `0062436 Create action plans from action item admin`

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
- `/reports/action-plans.xlsx` downloads scoped action plans as Excel.
- `/reports/action-plans.pdf` downloads a simple scoped PDF report.
- `/reports/action-plans-bilingual.txt` downloads bilingual report text.
- `/reports/action-plans/print/` renders a browser print report with `mode`
  values `fr`, `ar`, or `bilingual`.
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

Completed through GitHub project task 50 locally.

Last Done task:

- 50. `[M9] Add AI provider abstraction`

Next Todo task:

- 51. `[M9] Keep API keys out of source code`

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
- Admin action-entry UX:
  - Action plan selectors are searchable.
  - Action items can create or reuse their parent action plan by entering
    planning year, department, and plan type when `Plan d'action` is empty.
- Submission validation rules for required items, progress, forecasts, and
  indicators.
- Dashboard metrics:
  - completion by department
  - completion by year
  - actions by workflow status
  - late or blocked actions
- CSV dashboard summary export, scoped to the signed-in user's department
  access.
- Report exports:
  - Excel action-plan workbooks with one sheet per plan type.
  - Simple PDF action-plan reports.
  - Bilingual text reports with explicit missing-translation markers.
  - Browser print report views with French, Arabic, and bilingual modes.
- AI-assisted generation infrastructure:
  - Versioned prompt templates for draft action items and summaries.
  - Draft action-plan proposal service that does not save official records.
  - Grounded automatic report summary proposal service.
  - Human review model and services for accepting or rejecting AI proposals.
  - Provider abstraction with disabled and fake providers.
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

## M8 Reports And Exports

Completed tasks 41-45:

- Excel export at `/reports/action-plans.xlsx` using `openpyxl`.
- PDF export at `/reports/action-plans.pdf` using a dependency-free minimal
  PDF writer; richer Arabic layout is handled by the print view.
- Bilingual text export at `/reports/action-plans-bilingual.txt`.
- Export formatting preserves French accents, Arabic worksheet direction,
  spreadsheet-native dates and percentages, and safe text escaping for
  formula-like cell values.
- Printable HTML report at `/reports/action-plans/print/`.

## M9 AI-Assisted Generation

Completed tasks 46-50:

- Provider-neutral prompt templates at version `2026.07.v1`.
- Draft action-plan generation returns editable proposals and validates fake
  provider output before use.
- Automatic report summaries are grounded in scoped dashboard metrics.
- AI output review is audited through `AIGenerationProposal`; generated,
  reviewed, accepted, and rejected payloads are separate.
- Provider abstraction includes disabled and fake providers. Real providers are
  not connected yet.

## Tests

Most recent full verification:

```bash
.venv/bin/python manage.py test
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check
git diff --check
```

Result:

- 171 tests passed.
- Django system check passed.
- No missing migrations.
- Whitespace check passed.
- `compilemessages` could not run because system `msgfmt` is not installed;
  the French and Arabic `.mo` files were compiled with a small in-place Python
  compiler for these simple catalogs.

## Notes For Next Work

- Continue from task 51.
- Commit each task separately.
- Mark each GitHub project item Done after verification.
- Push after task batches when requested.

## Local Demo Data

For a useful Avancement demo in French admin:

1. Create `Annees de planification` with `annee courante` 2026.
2. In `Actions > Ajouter`, leave `Plan d'action` empty and fill:
   - `planning year`: 2026
   - `direction`: Direction generale
   - `type de plan`: Avancement de l'annee courante
3. Add several actions with different `taux d'avancement`, for example 25,
   60, 100, and one late/blocked item with past `date limite` and observation
   containing `blocked`.
4. View:
   - `/reports/action-plans/print/`
   - `/reports/action-plans.xlsx`
   - `/dashboard/export.csv`
