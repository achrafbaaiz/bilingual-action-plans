# AGENTS.md

## Project Overview

This repository is a Django 5.2 application for managing yearly bilingual
action plans. French is the default language and Arabic is also supported.
The project uses SQLite during development and is currently an initial
scaffold, so keep additions focused and avoid introducing infrastructure that
is not required by the task.

## Repository Layout

- `manage.py`: Django command-line entry point; defaults to development settings.
- `config/settings/base.py`: settings shared by every environment.
- `config/settings/dev.py`: local development overrides.
- `config/settings/prod.py`: production overrides and future hardening.
- `config/urls.py`: project-level URL routing.
- `apps/`: all project-owned Django applications.
- `templates/`: project-level templates when they are needed.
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
python manage.py runserver
```

The development server is available at `http://127.0.0.1:8000/`. Do not commit
`.venv/`, `db.sqlite3`, `.env`, Python cache files, or collected static files.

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
- Add short comments only for decisions or behavior that the code does not
  make clear by itself.
- Keep changes scoped to the requested behavior. Do not combine feature work
  with unrelated refactors or dependency upgrades.

There is currently no configured formatter, linter, or third-party test
runner. Do not claim those checks passed or add tool-specific configuration
unless the task explicitly introduces that tooling.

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
