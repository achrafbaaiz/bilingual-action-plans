# Project Memory

## Repository

- Path: `/home/achraf/Stage/bilingual-action-plans`
- Branch: `main`
- Remote: `https://github.com/achrafbaaiz/bilingual-action-plans.git`
- Latest completed backlog commit: `4b7abf4 Configure PostgreSQL for production`
- Latest platform upgrade commit: `a09c171 Build institutional monitoring platform`.
- Latest UI upgrade commit: `fdf1980 Add branded navigation and report center`.
- Latest workflow and usability commit: `29adaaf Improve platform usability and year workflows`.
- Latest action visibility fix: `c7739e0 Keep validated future actions visible`.
- Last synchronized commit before this handoff: `4a757ab Update memory after
  action visibility fix`.
- Current handoff adds detailed review routes, explicit notification read
  state, approval-request cancellation, complete form-error presentation, and
  the refined operational interface described below.
- Documentation baseline before this update: `6f2b86a Update project handoff documentation`.

## Product

Django 5.2 application for bilingual yearly action-plan management in French
and Arabic. Core domains are accounts, departments, action plans, imports,
reports, dashboard, and AI-assisted generation.

French is the default locale. Arabic is supported with right-to-left layout
and localized report output.

## Institutional Platform Upgrade

The project is no longer only an admin-backed action-plan scaffold. The normal
web interface now provides a complete operational workflow:

- Four active institutional directions: Etudes, Recherche, Formation
  Continue, and Secretariat General. Legacy department codes remain valid for
  non-destructive database upgrades but are deactivated by `seed_departments`.
- Department-specific tracking categories for enrollment, calendars,
  pedagogical validation, grades, research grants, milestones, PhD students,
  publications, trainees, partnerships, billing, programs, budgets, HR, and
  facilities.
- Login-protected, department-scoped action list, detail, create, and edit
  pages under `/actions/`.
- Global administrators have cross-department read visibility in the
  operational interface; departmental editing stays with the owning
  direction.
- Action-level approval requests route to application administrators and the
  Secretariat General. Decisions notify the requester.
- Each action approval and submitted plan now has a dedicated review page.
  Notifications link to the exact request or plan instead of a generic queue,
  and migration `0007_repair_notification_links` repairs older generic links
  where the matching workflow record can be identified.
- Notifications remain unread when the list is visited. Opening one marks only
  that notification as read, All/Unread/Read filters are available, and the
  authenticated user can mark all of their own notifications as read with a
  POST action. Stored destinations are restricted to internal paths.
- A requester can cancel their own pending approval request without deleting
  the action. Cancellation removes the request from the pending queue, marks
  the stale reviewer notification read, sends reviewers a cancellation update,
  and records `APPROVAL_CANCELLED` in the audit trail. Approved, rejected, or
  another user's request cannot be cancelled. Migration `0008` adds the
  `CANCELLED` approval status and cancellation audit-event choice.
- Plan submission, validation, and return remain available and now create
  audit events and notifications.
- `/actions/approvals/`, `/actions/audit/`, and `/actions/notifications/`
  expose the workflow queue, traceability log, and in-app notifications.
- The dashboard now renders real scoped KPIs, late actions, category totals,
  department progress, and recent updates.
- The dashboard and action register use real submit buttons in a compact
  segmented year control with the business labels Bilan, Current tracking, and
  Programming. The active period is filled and the controls show only the real
  calculated year and label, without link styling or N notation.
- Action creation accepts a typed reference year instead of requiring an admin
  to pre-create a `PlanYear`. Saving the first action creates an open cycle;
  closed or inactive historical cycles reject new actions.
- Links from a selected period prefill the reference year and action period,
  while cancel and back navigation preserve the period context.
- The action form is grouped into planning, action details, operational
  tracking, and primary indicator sections for faster data entry.
- The shared interface has a responsive off-canvas mobile sidebar, sticky top
  toolbar, consistent buttons and form states, dismissible messages, and
  loading or confirmation feedback for workflow operations.
- Browser-native alert/confirm prompts are not used. Shared `data-confirm`
  controls open the accessible dialog in `templates/base.html`, preserve the
  original submitter value, and use destructive styling for dangerous actions.
- Normal forms use `templates/includes/form_errors.html` and
  `templates/includes/form_field.html` to show every field/non-field error,
  link the summary to invalid controls, and mark required fields with a visible
  star. Empty POST requests remain bound so required-field errors are not lost.
- The global breadcrumb is present on operational pages. Opening a notification
  inserts Notifications into the destination breadcrumb and preserves that
  origin through approval, plan-review, and cancellation submissions.
- Action records are paginated at 25 rows, audit history is searchable and
  paginated at 50 rows, and notifications are paginated at 30 rows.
- The action register defaults to All periods for the selected cycle, so Bilan
  and validated Programming actions do not disappear when a user returns to
  the workspace. Period buttons remain available as explicit filters.
- Mobile action tables render as readable record rows. The action form hides
  realization outside Bilan and forecast outside Programming.
- Plan submission returns to the submitted plan's cycle and period instead of
  dropping the user into the default action view.
- Web action forms capture a primary KPI with unit, target, and achieved value;
  the dashboard and detail pages expose achieved-versus-target values.
- `python manage.py seed_demo --password 'Demo-2026!'` creates five demo users,
  eight representative actions, and a pending research-budget approval.
- Translation catalogs include the new French and Arabic interface. The
  dependency-free `scripts/compile_messages.py` compiles catalogs when GNU
  gettext is unavailable.
- Production uses WhiteNoise compressed manifest storage so Vercel can serve
  collected CSS and other static assets without a separate static server.
- The current visual baseline uses a light institutional sidebar so the
  source-controlled logo blends naturally, restrained green active states,
  standard typography weights, a compact dashboard metric strip, useful annual
  period summaries, natural-height progress/category panels, a full-width KPI
  register, and forms without decorative step circles.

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

- `/` renders the role-scoped live operational dashboard.
- `/accounts/login/` provides the bilingual platform login.
- `/actions/` provides the scoped action register and web forms.
- `/actions/approvals/` provides action and plan review queues.
- `/actions/audit/` provides the scoped audit history.
- `/actions/notifications/` provides in-app workflow notifications.
- `/imports/` validates and imports French or Arabic Excel worksheets.
- `/reports/` provides the scoped report center with planning-cycle and
  department filters plus print and download options.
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

Completed through GitHub project task 58 locally.

Last Done task:

- 58. `[M10] Configure PostgreSQL for production`

Next Todo task:

- All GitHub project items are Done.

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
  - API key and prompt redaction safeguards.
- Deployment and production readiness:
  - Deployment runbook in `docs/deployment.md`.
  - Production security hardening with HSTS, secure cookies, SSL redirect, and
    strict frame/referrer settings.
  - PostgreSQL production settings with connection health checks.
  - CI PostgreSQL service job for production-settings migrations and tests.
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

Completed tasks 46-51:

- Provider-neutral prompt templates at version `2026.07.v1`.
- Draft action-plan generation returns editable proposals and validates fake
  provider output before use.
- Automatic report summaries are grounded in scoped dashboard metrics.
- AI output review is audited through `AIGenerationProposal`; generated,
  reviewed, accepted, and rejected payloads are separate.
- Provider abstraction includes disabled and fake providers. Real providers are
  not connected yet.
- AI credentials are environment-only. Prompt, token, authorization, and
  API-key-like log fields are redacted.

## M10 Testing And Deployment

Completed tasks 52-58:

- Additional reusable domain test factories and service regression tests.
- Expanded Excel import tests for French/Arabic fixtures, missing headers,
  malformed values, dry-run rollback, and validation rollback.
- Permission matrix tests for report/export access by role and department.
- Translation and RTL tests for language persistence, Arabic print reports, and
  localized validation messages.
- Deployment documentation covering release steps, backups, restore, rollback,
  smoke checks, monitoring, and Supabase/PostgreSQL notes.
- Production hardening for Django deployment checks.
- PostgreSQL production configuration and CI verification.

## Tests

Most recent full verification:

```bash
.venv/bin/python manage.py test
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check
git diff --check
```

Result:

- 230 tests passed after notification ownership/read-state, approval
  cancellation, detailed review, form-error, and interface regression coverage
  was added.
- Playwright verification covered the dashboard, actions, action form,
  notifications, review details, confirmation dialogs, and sidebar at desktop
  and mobile widths. French and Arabic RTL dashboards had no document overflow
  or browser console errors.
- Django system check passed.
- No missing migrations.
- Whitespace check passed.
- Production deploy check passed with `config.settings.prod`.
- `compilemessages` cannot run because system `msgfmt` is not installed;
  `scripts/compile_messages.py` compiles the French and Arabic catalogs without
  that system dependency.

## Notes For Next Work

- The GitHub project backlog is complete.
- The user-facing README, contributor guidance, deployment notes, settings
  reference, app ownership guide, and this handoff were reconciled with the
  completed platform through the 2026-07-17 interface/workflow handoff.
- Future work should focus on deployment-specific support, a real AI provider,
  or dedicated student/research/finance master-data modules if the institution
  decides to track those entities beyond action-plan records.
- Keep using separate commits and update this file after meaningful milestones.

## Local Demo Data

Create or refresh the complete local demo with:

```bash
python manage.py seed_demo --password 'Demo-2026!'
```

Demo accounts:

- `admin_demo`: global institutional dashboard.
- `secretariat_demo`: Secretariat General and approval decisions.
- `etudes_demo`: Direction des Etudes workspace.
- `recherche_demo`: Direction de la Recherche and budget approval request.
- `formation_demo`: Direction de la Formation Continue workspace.

All accounts use the password passed to `seed_demo`. The command creates the
four directions, active planning cycle, representative actions, departmental
KPIs, audit events, notifications, and a pending research-budget approval.

## 2026-07-16 Handoff

- The institution logo is source-controlled at
  `apps/dashboard/static/images/inau_logo.png` and appears on the login screen
  and application sidebar.
- Sidebar navigation marks the current dashboard, actions, approvals, audit,
  import, or reports workspace, including nested pages.
- `/reports/` is the report center. It replaces the old direct redirect to the
  2026 print report and lets users select a planning cycle and visible
  department before printing or exporting.
- Dynamic period navigation and future-year action creation are implemented in
  commit `29adaaf`; future work must preserve the Bilan/current/programming
  mapping in `apps/actionplans/periods.py`.
- Commit `c7739e0` makes All periods the default action-register view and proves
  that validated Programming actions remain visible to their owning direction.
- Shared interface behavior lives in
  `apps/dashboard/static/dashboard/js/app.js`, with reusable form and pagination
  fragments under `templates/includes/`.
- The latest full verification passed all 230 tests. Desktop and mobile
  Playwright checks found no document overflow or browser console errors.
- Local `main` is intended to be synchronized completely with `origin/main`
  as part of this handoff.

## 2026-07-17 Handoff

- Approval notifications open `/actions/approvals/<id>/`; submitted-plan
  notifications open `/actions/plans/<id>/review/`. Secretariat reviewers can
  inspect the action, measure, period, responsible person, deadline, budget,
  indicators, requester, and reason before deciding.
- The notification center does not mark records read on page load. Opening a
  notification marks only that owned record read, while the bulk action updates
  all unread notifications owned by the signed-in user. Read and unread rows
  are visibly distinct and filterable.
- Pending approval requests can be withdrawn only by their requester. The
  underlying action remains available and can receive a later request.
- Required fields have a visible star. Action, login, import, approval-review,
  and plan-review forms expose complete error summaries and all inline errors.
- Shared confirmations use the application dialog; do not reintroduce
  `window.alert` or `window.confirm`.
- The current interface baseline is the white/light sidebar, transparent logo
  treatment, compact metric strip, real-year period controls with counts and
  progress, full-width department KPI register, sentence-case table labels,
  and unnumbered form sections.
- French and Arabic catalogs each compile 403 messages with
  `scripts/compile_messages.py`.
- Final verification on 2026-07-17: 230 tests passed; `manage.py check`,
  `makemigrations --check`, and `git diff --check` passed; desktop/mobile French
  and mobile Arabic RTL browser checks reported no overflow or console errors.
