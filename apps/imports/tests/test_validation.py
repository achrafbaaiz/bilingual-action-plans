from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from django.test import SimpleTestCase
from django.utils import translation

from apps.actionplans.models import ActionPlan
from apps.imports.parser import ImportedActionRow, parse_sheet
from apps.imports.validation import ImportRowError, validate_row, validate_sheet


FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "french_action_plan.xlsx"
)


class ImportValidationTests(SimpleTestCase):
    def test_valid_fixture_rows_report_no_errors(self):
        for sheet_name in ["Bilan N-1", "Avancement N", "Projet N+1"]:
            parsed = parse_sheet(FIXTURE_PATH, "fr", sheet_name)

            self.assertTrue(validate_sheet(parsed).is_valid)

    def test_reports_missing_bilan_required_fields(self):
        row = ImportedActionRow(
            source_row_number=7,
            plan_type=ActionPlan.PlanType.BILAN,
            objective="",
            measure="",
            realization="",
        )

        errors = validate_row(row)

        self.assertIn(
            ImportRowError(7, "objective", "Objective is required."),
            errors,
        )
        self.assertIn(
            ImportRowError(7, "measure", "Measure is required."),
            errors,
        )
        self.assertIn(
            ImportRowError(7, "realization", "Realization is required for bilan rows."),
            errors,
        )

    def test_reports_advancement_progress_errors(self):
        missing = ImportedActionRow(
            source_row_number=8,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
            objective="Objective",
            measure="Measure",
        )
        too_high = replace(missing, source_row_number=9, progress_rate=Decimal("1000"))
        with translation.override("en"):
            too_high_errors = validate_row(too_high)

        self.assertIn(
            ImportRowError(
                8,
                "progress_rate",
                "Progress rate is required for advancement rows.",
            ),
            validate_row(missing),
        )
        self.assertIn(
            ImportRowError(
                9,
                "progress_rate",
                "Progress rate must be between 0 and 999.99.",
            ),
            too_high_errors,
        )

    def test_reports_missing_project_forecast_and_indicator(self):
        row = ImportedActionRow(
            source_row_number=10,
            plan_type=ActionPlan.PlanType.PROJECT,
            objective="Objective",
            measure="Measure",
            forecast="",
            indicator=None,
        )

        errors = validate_row(row)

        self.assertIn(
            ImportRowError(10, "forecast", "Forecast is required for project rows."),
            errors,
        )
        self.assertIn(
            ImportRowError(10, "indicator", "Indicator is required for project rows."),
            errors,
        )
