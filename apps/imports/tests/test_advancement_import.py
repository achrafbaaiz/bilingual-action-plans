from decimal import Decimal
from pathlib import Path

from django.test import SimpleTestCase

from apps.actionplans.models import ActionPlan
from apps.imports.parser import parse_sheet


FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "french_action_plan.xlsx"
)


class AdvancementImportTests(SimpleTestCase):
    def test_imports_current_year_advancement_rows(self):
        parsed = parse_sheet(FIXTURE_PATH, "fr", "Avancement N")

        self.assertEqual(parsed.plan_type, ActionPlan.PlanType.ADVANCEMENT)
        self.assertEqual(len(parsed.rows), 2)
        self.assertEqual(parsed.rows[0].source_row_number, 3)
        self.assertEqual(parsed.rows[0].objective, "Moderniser le suivi")
        self.assertEqual(parsed.rows[0].measure, "Collecte mensuelle")
        self.assertEqual(parsed.rows[0].forecast, "Collecter les indicateurs")
        self.assertEqual(parsed.rows[0].progress_rate, Decimal("35"))
        self.assertEqual(parsed.rows[0].observations, "En cours")

    def test_imports_fractional_advancement_as_percentage(self):
        parsed = parse_sheet(FIXTURE_PATH, "fr", "Avancement N")

        self.assertEqual(parsed.rows[1].source_row_number, 4)
        self.assertEqual(parsed.rows[1].progress_rate, Decimal("50.0"))
        self.assertEqual(parsed.rows[1].deadline.isoformat(), "2026-05-31")
