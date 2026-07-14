from decimal import Decimal
from pathlib import Path

from django.test import SimpleTestCase

from apps.actionplans.models import ActionPlan
from apps.imports.parser import parse_sheet


FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "french_action_plan.xlsx"
)


class BilanImportTests(SimpleTestCase):
    def test_imports_previous_year_bilan_rows(self):
        parsed = parse_sheet(FIXTURE_PATH, "fr", "Bilan N-1")

        self.assertEqual(parsed.plan_type, ActionPlan.PlanType.BILAN)
        self.assertEqual(len(parsed.rows), 3)
        self.assertEqual(parsed.rows[0].source_row_number, 3)
        self.assertEqual(parsed.rows[0].objective, "Ameliorer le service")
        self.assertEqual(parsed.rows[0].measure, "Mesure realisee A")
        self.assertEqual(parsed.rows[0].realization, "Livree")
        self.assertEqual(parsed.rows[0].progress_rate, Decimal("100"))
        self.assertEqual(parsed.rows[0].deadline.isoformat(), "2025-03-31")

    def test_reuses_merged_bilan_objective_for_repeated_rows(self):
        parsed = parse_sheet(FIXTURE_PATH, "fr", "Bilan N-1")

        self.assertEqual(parsed.rows[1].source_row_number, 4)
        self.assertEqual(parsed.rows[1].objective, "Ameliorer le service")
        self.assertEqual(parsed.rows[1].measure, "Mesure realisee B")
        self.assertEqual(parsed.rows[1].realization, "Livree partiellement")

    def test_ignores_bilan_formula_total_row(self):
        parsed = parse_sheet(FIXTURE_PATH, "fr", "Bilan N-1")

        self.assertEqual(
            [row.source_row_number for row in parsed.rows],
            [3, 4, 5],
        )
