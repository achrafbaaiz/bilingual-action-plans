"""Tests for deployment-only settings contracts."""

from pathlib import Path
import os
import subprocess
import sys

from django.test import SimpleTestCase


BASE_DIR = Path(__file__).resolve().parents[3]


class ProductionSettingsTests(SimpleTestCase):
    def run_settings_import(self, database_url=None, postgres_url=None):
        env = os.environ.copy()
        env.pop("DATABASE_URL", None)
        env.pop("POSTGRES_URL", None)
        env.update(
            {
                "DJANGO_SETTINGS_MODULE": "config.settings.prod",
                "DJANGO_SECRET_KEY": "test-secret-key",
                "DJANGO_ALLOWED_HOSTS": "example.com",
            }
        )
        if database_url is not None:
            env["DATABASE_URL"] = database_url
        if postgres_url is not None:
            env["POSTGRES_URL"] = postgres_url

        return subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "from django.conf import settings; "
                    "database = settings.DATABASES['default']; "
                    "print(database['ENGINE']); "
                    "print(database['NAME']); "
                    "print(database['USER']); "
                    "print(database['HOST']); "
                    "print(database.get('OPTIONS', {})); "
                    "print(database['CONN_MAX_AGE']); "
                    "print(database['CONN_HEALTH_CHECKS']); "
                    "print(settings.DEBUG); "
                    "print(settings.SESSION_COOKIE_SECURE); "
                    "print(settings.CSRF_COOKIE_SECURE); "
                    "print(settings.SECURE_SSL_REDIRECT); "
                    "print(settings.SECURE_HSTS_SECONDS); "
                    "print(settings.SECURE_HSTS_INCLUDE_SUBDOMAINS); "
                    "print(settings.SECURE_HSTS_PRELOAD); "
                    "print(settings.X_FRAME_OPTIONS); "
                    "print(settings.SECURE_REFERRER_POLICY)"
                ),
            ],
            cwd=BASE_DIR,
            env=env,
            capture_output=True,
            check=False,
            text=True,
        )

    def test_production_settings_accept_postgres_database_url(self):
        result = self.run_settings_import(
            database_url="postgres://user:pass@localhost:5432/bilingual_action_plans"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("django.db.backends.postgresql", result.stdout)
        self.assertIn("bilingual_action_plans", result.stdout)
        self.assertIn("60", result.stdout)
        self.assertIn("True", result.stdout)

    def test_production_settings_accept_postgres_url_variable(self):
        result = self.run_settings_import(
            postgres_url="postgres://user:pass@localhost:5432/bilingual_action_plans"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("django.db.backends.postgresql", result.stdout)
        self.assertIn("user", result.stdout)
        self.assertIn("localhost", result.stdout)

    def test_production_settings_remove_supabase_metadata_option(self):
        result = self.run_settings_import(
            postgres_url=(
                "postgres://user:pass@aws-0-us-east-1.pooler.supabase.com:6543/"
                "postgres?sslmode=require&supa=base-pooler.x"
            )
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("'sslmode': 'require'", result.stdout)
        self.assertNotIn("'supa'", result.stdout)

    def test_production_settings_reject_sqlite_database_url(self):
        result = self.run_settings_import(database_url="sqlite:///db.sqlite3")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires POSTGRES_URL or DATABASE_URL to use", result.stderr)

    def test_production_settings_enable_secure_defaults(self):
        result = self.run_settings_import(
            postgres_url="postgres://user:pass@localhost:5432/bilingual_action_plans"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        output_lines = result.stdout.splitlines()
        self.assertIn("False", output_lines)
        self.assertGreaterEqual(int(output_lines[-5]), 31536000)
        self.assertEqual(output_lines[-4], "True")
        self.assertEqual(output_lines[-3], "True")
        self.assertEqual(output_lines[-2], "DENY")
        self.assertEqual(output_lines[-1], "same-origin")
