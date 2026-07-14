from decimal import Decimal
from pathlib import Path

from django.test import SimpleTestCase

from apps.actionplans.models import ActionPlan
from apps.imports.parser import parse_sheet


FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "french_action_plan.xlsx"
)


class ProjectImportTests(SimpleTestCase):
    def test_imports_next_year_project_rows(self):
        parsed = parse_sheet(FIXTURE_PATH, "fr", "Projet N+1")

        self.assertEqual(parsed.plan_type, ActionPlan.PlanType.PROJECT)
        self.assertEqual(len(parsed.rows), 2)
        self.assertEqual(parsed.rows[0].source_row_number, 3)
        self.assertEqual(parsed.rows[0].objective, "Lancer le portail")
        self.assertEqual(parsed.rows[0].measure, "Cadrage fonctionnel")
        self.assertEqual(parsed.rows[0].forecast, "Rediger le cahier des charges")
        self.assertEqual(parsed.rows[0].deadline.isoformat(), "2027-02-28")

    def test_imports_project_indicator_details(self):
        parsed = parse_sheet(FIXTURE_PATH, "fr", "Projet N+1")

        self.assertIsNotNone(parsed.rows[0].indicator)
        self.assertEqual(parsed.rows[0].indicator.label, "Taux de cadrage")
        self.assertEqual(parsed.rows[0].indicator.unit, "%")
        self.assertEqual(parsed.rows[0].indicator.target_value, Decimal("100"))
        self.assertEqual(parsed.rows[1].indicator.label, "Exports generes")
        self.assertEqual(parsed.rows[1].indicator.target_value, Decimal("4"))
