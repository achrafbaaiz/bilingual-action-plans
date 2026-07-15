# Domain Apps

Project-owned Django applications live under this package. Keep each domain's
models, forms, services, admin registration, URL routing, templates, and tests
inside the owning app unless the code is genuinely shared.

## `accounts`

Authentication-adjacent behavior owned by the project. This app is responsible
for custom user roles, role labels, account admin customization, and the
user-facing login and logout views.

Keep department authorization checks in `departments` when the rule is about
department scope, even when the current user is the input.

## `departments`

Department and direction ownership rules. This app is responsible for the
Department model, predefined directions, department-scoped permissions, and
queries that answer which departments a user can administer or manage.

Avoid storing plan workflow logic here. Department data should describe
organizational scope, not action-plan status.

## `actionplans`

Yearly action-plan domain logic. This app is responsible for plan years,
action plans, action items, indicators, workflow states, validation rules, and
the UI/API surfaces that manage those records.

Keep import parsing in `imports`; this app should receive already-normalized
domain data when possible.

## `imports`

Excel workbook ingestion and validation. This app is responsible for analyzing
French and Arabic workbook structures, mapping workbook columns to domain
fields, handling merged cells, validating imported rows, and reporting import
errors.

Persistence should flow through `actionplans` and `departments` models instead
of duplicating domain concepts inside import-only models.

## `reports`

Read-side reporting for validated action-plan data. This app is responsible
for the filtered report center, report queries, print views, exports, and
presentation-specific aggregation that should not mutate plan workflow state.

Keep dashboard summaries in `dashboard` when they are optimized for the main
operational landing page rather than reusable reports or exports.

## `dashboard`

Operational overview pages and summary widgets. This app is responsible for
the first-screen experience, status counts, recent activity, and role-specific
shortcuts into action-plan workflows.

Do not duplicate reporting or import logic here. Dashboard views should call
queries from the owning domain where possible.

## `ai_generation`

AI-assisted drafting features. This app is responsible for prompt templates,
generation requests, review state, and safeguards around generated action-plan
content.

Generated content should remain draft data until reviewed and saved through
the `actionplans` domain.

The current provider is intentionally disabled unless deployment configuration
selects one. Provider output must remain a proposal until a human accepts or
rejects it; do not save generated text directly as an official plan.
