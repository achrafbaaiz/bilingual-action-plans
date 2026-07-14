from pathlib import Path
from tempfile import NamedTemporaryFile

from django.core.exceptions import ValidationError
from django.test import TestCase
from openpyxl import Workbook, load_workbook

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department
from apps.imports.parser import (
    ImportedActionRow,
    MissingWorkbookHeaderError,
    ParsedSheet,
    parse_sheet,
)
from apps.imports.services import import_parsed_sheet


FIXTURES = Path(__file__).resolve().parent / "fixtures"


class ExcelImportSuiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)

    def test_french_and_arabic_fixtures_cover_all_sheet_types(self):
        cases = [
            (FIXTURES / "french_action_plan.xlsx", "fr", ["Bilan N-1", "Avancement N", "Projet N+1"]),
            (FIXTURES / "arabic_action_plan.xlsx", "ar", ["حصيلة N-1", "تتبع N", "مشروع N+1"]),
        ]

        for path, language, sheet_names in cases:
            for sheet_name in sheet_names:
                parsed = parse_sheet(path, language, sheet_name)
                self.assertGreater(len(parsed.rows), 0)

    def test_missing_required_header_reports_clear_error(self):
        source = FIXTURES / "french_action_plan.xlsx"
        workbook = load_workbook(source)
        sheet = workbook["Avancement N"]
        sheet["A2"] = "Objectif supprime"
        with NamedTemporaryFile(suffix=".xlsx") as temp_file:
            workbook.save(temp_file.name)

            with self.assertRaises(MissingWorkbookHeaderError) as context:
                parse_sheet(temp_file.name, "fr", "Avancement N")

        self.assertIn("Objectif", str(context.exception))

    def test_malformed_percentage_and_date_are_parsed_as_none(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Avancement N"
        sheet.append([])
        sheet.append(
            [
                "Objectif",
                "Mesure",
                "Prevision",
                "Realisation",
                "Taux avancement",
                "Observations",
                "Indicateur",
                "Unite",
                "Valeur cible",
                "Echeance",
            ]
        )
        sheet.append(["Objectif", "Mesure", "", "", "abc", "", "", "", "", "not-date"])
        with NamedTemporaryFile(suffix=".xlsx") as temp_file:
            workbook.save(temp_file.name)

            parsed = parse_sheet(temp_file.name, "fr", "Avancement N")

        self.assertIsNone(parsed.rows[0].progress_rate)
        self.assertIsNone(parsed.rows[0].deadline)

    def test_dry_run_rolls_back_created_plan_and_items(self):
        parsed = parse_sheet(FIXTURES / "french_action_plan.xlsx", "fr", "Avancement N")

        result = import_parsed_sheet(
            parsed_sheet=parsed,
            plan_year=self.plan_year,
            department=self.department,
            dry_run=True,
        )

        self.assertTrue(result.dry_run)
        self.assertEqual(result.created_items, len(parsed.rows))
        self.assertEqual(ActionPlan.objects.count(), 0)
        self.assertEqual(ActionItem.objects.count(), 0)

    def test_invalid_rows_do_not_create_partial_records(self):
        parsed = ParsedSheet(
            language="fr",
            sheet_name="Avancement N",
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
            rows=(
                ImportedActionRow(
                    source_row_number=3,
                    plan_type=ActionPlan.PlanType.ADVANCEMENT,
                    objective="Objective",
                    measure="Measure",
                    progress_rate=None,
                ),
            ),
        )

        with self.assertRaises(ValidationError):
            import_parsed_sheet(
                parsed_sheet=parsed,
                plan_year=self.plan_year,
                department=self.department,
            )

        self.assertEqual(ActionPlan.objects.count(), 0)
