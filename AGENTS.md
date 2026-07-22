# AGENTS.md

## Project Overview

This repository is a Django 5.2 application for managing yearly bilingual
institutional action plans. French is the default language and Arabic is
supported with right-to-left layouts. The platform provides department-scoped
workspaces, approval workflows, Excel imports, dashboards, reports,
notifications, and audit history. It uses SQLite during development and
PostgreSQL in production. Keep additions focused and extend the existing
domain and permission boundaries instead of creating parallel workflows.

## Repository Layout

- `manage.py`: Django command-line entry point; defaults to development settings.
- `config/settings/base.py`: settings shared by every environment.
- `config/settings/dev.py`: local development overrides.
- `config/settings/prod.py`: hardened PostgreSQL and WhiteNoise production settings.
- `config/urls.py`: project-level URL routing.
- `apps/`: all project-owned Django applications.
- `templates/`: project-level templates when they are needed.
- `docs/`: deployment and Excel import documentation.
- `memory.md`: implementation and handoff state for future work sessions.
- `staticfiles/`: collected static output; generated and ignored by Git.

Keep domain code in a dedicated package under `apps/`. Register applications
with their full dotted path, such as `apps.plans`, and keep each app's models,
views, forms, admin registration, URLs, templates, and tests close together.
Only cross-application wiring belongs in `config/`.

## Local Setup

Use the repository virtual environment when it exists:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo --password 'Demo-2026!'
python manage.py runserver
```

The development server is available at `http://127.0.0.1:8000/`. Do not commit
`.venv/`, `db.sqlite3`, `.env`, Python cache files, or collected static files.

The demo command creates role-specific accounts and representative records for
the four active directions. Keep it idempotent when adding demo data.

## Product and Permission Boundaries

- `accounts` owns users and roles.
- `departments` owns organizational scope and visibility rules.
- `actionplans` owns plans, actions, indicators, approvals, notifications, and
  audit events.
- `imports` owns workbook parsing, validation, and row diagnostics.
- `reports` owns filtered print and download outputs.
- `dashboard` owns the role-scoped operational overview.
- `ai_generation` owns draft generation and mandatory human review safeguards.

The active directions are Direction des Etudes, Direction de la Recherche,
Direction de la Formation Continue, and Secretariat General. Contributors and
viewers only read their assigned direction. Direction managers and global
administrators have institution-wide read visibility across actions,
dashboards, reports, and audit history, while normal edits remain restricted to
the owning direction. Secretariat General reviewers can process the
cross-department approval queue. Preserve the distinction between broad read
visibility and department-owned writes in views, exports, imports, and service
functions. Use the helpers in `apps.actionplans.visibility` for commitment read
queries; do not relax `apps.departments.permissions` to implement read access.

The report center is deliberately simple. `/reports/` presents one selector
whose options combine the real calendar year with Bilan, Action plan, or
Programming, followed by one button that opens the document. Do not
reintroduce report cards, statistics, department or language filters,
individual-action reports, or charts in this workspace. Direction managers
and administrators retain institution-wide read access; restricted roles
retain their scoped report data even when query parameters are changed
directly.
Printable plan reports use one consolidated HTML table for every direction
visible to the actor. Direction separators belong inside that table; do not
split the document into one sheet or forced print page per direction. Keep the
same period-specific institutional columns as the source workbook and format
the output for A4 landscape printing. Preserve repeated table headers, merged
objective/measure rows, readable print colors, and the browser preview when
printing or saving as PDF. The preview toolbar should remain limited to back
and print/save controls.
Its main table must keep the supplied institution's period-specific structure:
Bilan uses objective/measure/indicator/forecast/achievement/observation,
Avancement uses objective/measure/description/progress/observation, and Projet
uses objective/measure/indicator/forecast/observation. Additional metadata may
follow the main table, but must not replace that recognizable layout.

## Development Conventions

- Target the Python version supported by Django 5.2 and use standard Django
  APIs before adding dependencies.
- Follow PEP 8, use four-space indentation, and add type hints to new
  non-trivial functions where they improve clarity.
- Keep views thin. Put validation in forms or serializers and reusable domain
  behavior in model methods or small service modules.
- Use Django ORM queries rather than raw SQL unless a measured need justifies
  raw SQL.
- Give URLs stable names and use namespaced, app-local URL configurations.
- Use Django templates and static asset conventions; do not place generated
  files in source directories.
- Preserve the branded sidebar, active-navigation state, and responsive layout
  when adding normal web pages. New primary workspaces should be represented in
  `apps.actionplans.context_processors.application_context`.
- Reuse `templates/includes/form_field.html` and
  `templates/includes/form_errors.html` for normal forms, and
  `templates/includes/pagination.html` for paginated lists. A bound form must
  show every field and non-field error in the summary and inline, and every
  required field must retain the visible required marker.
  The compound action form uses
  `templates/actionplans/includes/action_form_errors.html` so main-form,
  measure-formset, and custom-field-formset errors appear once in a single
  field-specific summary. Preserve measure/field numbering, inline errors,
  invalid-field highlighting, and first-error focus.
  Extend `apps/dashboard/static/dashboard/js/app.js` for small shared
  interactions instead of introducing page-specific frameworks.
- Add short comments only for decisions or behavior that the code does not
  make clear by itself.
- Keep changes scoped to the requested behavior. Do not combine feature work
  with unrelated refactors or dependency upgrades.

There is currently no configured formatter, linter, or third-party test
runner. Do not claim those checks passed or add tool-specific configuration
unless the task explicitly introduces that tooling.

## Planning Periods

- `PlanYear.reference_year` is the institutional cycle selected by the user.
- Keep the period mapping centralized in `apps/actionplans/periods.py`:
  `BILAN` displays `reference_year - 1`, `ADVANCEMENT` displays
  `reference_year`, and `PROJECT` displays `reference_year + 1`.
- Show real calendar years and translated business labels in the interface;
  do not expose N-1/N/N+1 as the primary navigation.
- Authorized users may type a future reference year when creating an action.
  The form creates the corresponding open `PlanYear` on first save, while
  closed or inactive cycles remain read-only.
- Preserve the selected cycle and period in list, detail, create, edit, cancel,
  workflow, and pagination navigation.
- When the selected plan already exists in a non-editable status, explain its
  exact period, year, direction, and status before submission and attach any
  server-side error to the period control rather than a generic form error.
- Keep period-specific fields adaptive: realization belongs to Bilan and
  forecast belongs to Programming unless the domain model is deliberately
  changed with tests and migrations.
- Bilan realization and Programming forecast are required when a normal action
  is saved. Existing incomplete records remain editable; failed plan submission
  must identify every affected action and link directly to its highlighted
  correction field instead of collapsing the errors into one message.

## Actions And Measures

- `ActionItem` represents the objective-level action. Its ordered
  `ActionMeasure` children represent the operational measures that contribute
  to that objective; do not restore a one-measure-per-action interface.
- Every measure has its own progress rate. The action-level measure progress is
  the average of the recorded child measures and the legacy summary fields are
  synchronized only for backward compatibility with existing queries.
- The normal action form intentionally mirrors the institutional workbook. It
  exposes the cycle, period, objective, optional action date/deadline, ordered
  measures and progress, adaptive description/forecast/realization/indicator/
  observations fields, and the ordered custom-field editor. Do not reintroduce
  category, responsible person, budget, a duplicate objective-progress input,
  or detailed KPI value inputs into this form without an explicit institutional
  requirement. Existing values for omitted model fields must remain unchanged
  when an action is edited.
- Progress values may exceed 100 when the institutional workbook records an
  overachievement. Keep visual tracks bounded by their container while showing
  the real numeric value.
- Direction managers have institution-wide read visibility but can modify only
  actions owned by their assigned direction. Contributors retain the existing
  direction-scoped contribution permissions; closed cycles and non-editable
  plan statuses remain read-only for every departmental role.
- Excel rows with the same carried-forward objective become ordered measures of
  one action. Preserve measure-level progress and source order during import,
  rollover, generation, audit snapshots, and report export.
- `ActionItem.progress_rate` is objective-level progress and
  `ActionItem.measure_progress_rate` is measure-level execution. Existing
  records may fall back to objective progress through
  `effective_measure_progress_rate`, but new forms and imports should persist
  the measure value explicitly.
- Closing a cycle is an application-admin workflow, not a direct model edit.
  `close_and_rollover_plan_year` blocks unresolved submissions and approvals,
  freezes the source cycle, creates the next cycle's Bilan records, and keeps
  `carried_from` lineage. Closed cycles remain selectable but read-only.

## Interface Behavior

- The normal interface is an operational workspace, not a marketing site.
  Keep controls compact, predictable, and suitable for repeated data entry.
- Sidebar entries and action buttons must respect the same permission checks
  as their destination views; hiding a control is not a substitute for server
  authorization.
- Preserve the off-canvas mobile sidebar, sticky top bar, dismissible messages,
  loading feedback, confirmation prompts, and mobile record-table treatment.
- Preserve the current light sidebar, transparent logo treatment, restrained
  green active state, compact metric strip, natural-height dashboard sections,
  and unnumbered form-section hierarchy. Do not reintroduce a dark logo card,
  decorative step circles, generic marketing eyebrows, or stretched empty
  dashboard panels.
- Preserve the readable shared typography, useful desktop top-bar context,
  centered action-form width, sticky save controls, calm bordered work areas,
  and card-like mobile table records. Keep the skip link visually hidden until
  focused and do not let sticky controls cover the focused form field.
- Use real buttons for state-changing or form-submission controls and links for
  navigation. Preserve the submitted button name/value when adding loading
  states because period selection relies on those values.
- Never use browser `alert()` or `confirm()`. Use the shared dialog and
  `data-confirm` contract in `templates/base.html` and
  `apps/dashboard/static/dashboard/js/app.js`; destructive commands must
  retain destructive confirmation styling.
- Keep the global breadcrumb on operational pages. When a workflow starts from
  Notifications, preserve the Notifications origin through detail, review,
  cancellation, and validation redirects.
- Action-specific nonstandard data belongs in ordered
  `ActionItemExtraField` records. Preserve the shared formset editor, complete
  error display, keyboard-accessible add/remove/reorder controls, and export
  support instead of adding one-off nullable columns for local needs.
- Every new user-facing string must be added to both French and Arabic catalogs.
  Compile catalogs with `scripts/compile_messages.py` when GNU gettext is not
  installed.
- Error summaries must state that submitted values were retained, link every
  field error to its control, and expose `data-form-error-summary` so the shared
  script can focus the first correction. Use explicit business-oriented
  `error_messages` for normal required, invalid, range, and selection failures
  instead of relying on Django's generic required-field text.
- For substantial interface changes, verify representative desktop and mobile
  pages and check for document overflow, inaccessible controls, and browser
  console errors.

## Approval And Notification Workflow

- Approval and submitted-plan notifications must link to their exact review
  records, not the generic approval queue. Preserve the legacy-link repair in
  migration `0007_repair_notification_links`.
- Visiting the notification list must not mark notifications read. Opening an
  owned notification marks only that record read; bulk read is a CSRF-protected
  POST scoped to the authenticated recipient. Never redirect to an external
  notification URL.
- Only the requester may cancel their own `PENDING` approval request. Do not
  delete the action when withdrawing a request, and do not allow cancellation
  to replace reviewer approval/rejection. Cancellation must remain audited and
  notify institutional reviewers.
- Approval review and cancellation use row locking in the domain service so a
  concurrent decision cannot overwrite a cancellation or another review.
- Secretariat reviewers may use dedicated approval and plan-review detail
  routes for cross-department decisions. Do not relax normal action-detail
  department scoping to make those pages work.
- Audit events for action creation and updates must include structured
  before/after snapshots from `apps.actionplans.audit`. Rollover and generated
  commitments must record their source and copy custom fields so historical
  commitments remain reconstructable.

## Bilingual Behavior

- Preserve both `fr` and `ar`; never assume all users read one language.
- Wrap user-facing Python strings with Django translation utilities and use
  `{% trans %}` or `{% blocktrans %}` in templates.
- Keep translations in locale catalogs rather than duplicating templates by
  language unless the layouts genuinely differ.
- Test Arabic content with right-to-left direction, text alignment, mixed
  numerals, and long labels. Prefer logical CSS properties such as
  `margin-inline-start` over left/right-specific properties.
- Store text as Unicode and avoid transliterating Arabic data.
- Keep internal identifiers, field names, and code in English.

## Models and Migrations

- Every model change must include its generated migration.
- Review generated migrations before committing them; do not hand-edit an
  existing applied migration to change behavior.
- Use database constraints for invariants that must survive every code path.
- Provide deterministic ordering where list output depends on it.
- Avoid destructive or irreversible data migrations when a staged migration
  can preserve existing records.

After model changes, run:

```bash
python manage.py makemigrations --check
python manage.py migrate
```

## Security and Configuration

- Never commit real secret keys, credentials, tokens, or production hostnames.
- Keep shared defaults in `base.py` and environment-specific behavior in the
  appropriate settings module.
- Production secrets and deployment values must come from the environment.
- Production must use `config.settings.prod` with `POSTGRES_URL` or
  `DATABASE_URL`; do not add a SQLite production fallback.
- Preserve CSRF protection, authentication checks, and Django's automatic
  escaping. Validate uploaded files and user-controlled input at trust
  boundaries.
- Do not enable `DEBUG` in production or silently weaken a security setting to
  make a test pass.

## Tests and Verification

Place tests in the owning app, either in `tests.py` for a small app or a
`tests/` package as coverage grows. Name test methods after observable
behavior. Cover permissions, validation, language-dependent output, and error
paths in addition to the successful path.

Run the narrowest relevant tests while developing, then the full baseline:

```bash
python manage.py test
python manage.py check
python manage.py makemigrations --check
```

For changes to production settings, also run:

```bash
DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py check --deploy
```

Report any check that could not be run and the reason. A task is complete when
the implementation, migrations, tests, and user-facing translations required
by the change are all included, and the relevant checks pass.
