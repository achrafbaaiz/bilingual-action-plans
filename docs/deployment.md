# Deployment Guide

This project is a Django 5.2 application targeting Python 3.13 and PostgreSQL
for production. Local development uses SQLite, but production must use
`config.settings.prod`.

## Required Environment

Set these variables in the deployment platform secret store:

- `DJANGO_SETTINGS_MODULE=config.settings.prod`
- `DJANGO_SECRET_KEY`: unique deployment secret.
- `DJANGO_ALLOWED_HOSTS`: comma-separated public host names.
- `POSTGRES_URL`: PostgreSQL URL. `DATABASE_URL` is accepted as fallback.

Optional variables:

- `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated HTTPS origins.
- `AI_GENERATION_PROVIDER`: defaults to `disabled`.
- `AI_PROVIDER_API_KEY`: only set in secret storage when a real provider exists.
- `AI_PROVIDER_TIMEOUT_SECONDS`: defaults to `30`.
- `POSTGRES_CONN_MAX_AGE`: persistent connection lifetime in seconds. Defaults
  to `60`.

Do not commit `.env`, API keys, database passwords, or production host secrets.

## Release Steps

From the deployed source revision:

```bash
python -m pip install -r requirements.txt
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py seed_departments
```

Create the first administrator with:

```bash
python manage.py createsuperuser
```

For platforms such as Vercel that separate build and runtime commands, run
`collectstatic` during build and run `migrate` from a release command or a
controlled one-off job before sending traffic to the new version.

## Database

Use a managed PostgreSQL database with backups enabled. For Supabase pooled
connections, prefer the pooler URL in `POSTGRES_URL` and keep `sslmode=require`.
The settings layer ignores unrelated URL query parameters before handing the
connection to psycopg.

The application user needs privileges to connect, run migrations, create and
alter tables, create indexes and constraints, and read/write application data.
Use a separate owner/admin credential for manual database administration when
your hosting provider supports it.

Production settings enable Django connection health checks and a default
`CONN_MAX_AGE` of 60 seconds. If the deployment platform already provides
aggressive connection pooling, reduce `POSTGRES_CONN_MAX_AGE` or set it to `0`.

Minimum operational expectations:

- Daily automated backups.
- A tested restore path into a staging database.
- Restricted database credentials for the application.
- Migrations run exactly once per release.

CI runs a production-settings job against PostgreSQL 16 to validate migrations
and the test suite beyond the SQLite development path.

## Static Files

Static files are collected into `staticfiles/` by `collectstatic` and served by
WhiteNoise from the deployed application image. A separate CDN can still be
placed in front of `DJANGO_STATIC_URL`, but is not required for the first
Vercel deployment.

## Rollback

If a release fails before migrations, redeploy the previous Git revision.

If a release fails after migrations:

1. Stop new traffic to the failing release.
2. Redeploy the previous known-good revision.
3. Restore the latest pre-release database backup when the migration is not
   backward compatible.
4. Re-run smoke checks:
   - `/admin/`
   - `/`
   - `/reports/`

Avoid destructive data migrations unless a backup and rollback plan have been
tested.

## Smoke Checks

After deployment:

```bash
python manage.py check --deploy
python manage.py migrate --check
```

Then verify in a browser:

- Admin login works.
- Operational login and logout work at `/accounts/login/`.
- The role-scoped dashboard and `/actions/` pages load with styles.
- A direction manager can validate an Excel workbook from `/imports/`.
- A research approval appears in the Secretariat General queue.
- The audit history records the workflow decision.
- French and Arabic language switching works.
- Action item creation can auto-create an action plan from year, department,
  and plan type.
- Dashboard CSV export downloads.
- The `/reports/` center filters by planning cycle and permitted department.
- French, Arabic, and bilingual print views render, and report downloads work.

## Monitoring

At minimum, capture:

- Django errors and 500 responses.
- Database connection errors.
- Slow requests for report exports.
- Failed login attempts.

Application-owned AI logs redact prompt and credential fields, but provider
requests and responses should still be treated as sensitive operational data.
