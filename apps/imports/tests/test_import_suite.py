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

    def test_excel_percentage_format_preserves_overachievement(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Avancement N"
        sheet.append([])
        sheet.append(["Objectif", "Mesure", "Taux avancement"])
        sheet.append(["Objectif", "Mesure", 1.5])
        sheet["C3"].number_format = "0%"
        with NamedTemporaryFile(suffix=".xlsx") as temp_file:
            workbook.save(temp_file.name)

            parsed = parse_sheet(temp_file.name, "fr", "Avancement N")

        self.assertEqual(parsed.rows[0].progress_rate, 150)

    def test_detects_calendar_year_sheet_and_real_world_header_row(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Avancement 2026"
        for _row in range(6):
            sheet.append([])
        sheet.append(
            [
                None,
                "Objectif",
                "Programme d’action (1er semestre 2026) – Mesures et actions entreprises",
                "Brève description des réalisations / de l’état d’avancement",
                "Taux de réalisation",
                "Observations",
            ]
        )
        sheet.append(
            [
                1,
                "Objectif institutionnel",
                "Mesure opérationnelle",
                "Travaux engagés",
                0.75,
                "En cours",
            ]
        )
        with NamedTemporaryFile(suffix=".xlsx") as temp_file:
            workbook.save(temp_file.name)

            parsed = parse_sheet(temp_file.name, "fr", "Avancement N")

        self.assertEqual(parsed.sheet_name, "Avancement 2026")
        self.assertEqual(parsed.rows[0].description, "Travaux engagés")
        self.assertEqual(parsed.rows[0].progress_rate, 75)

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

    def test_advancement_import_preserves_measure_level_progress(self):
        parsed = parse_sheet(
            FIXTURES / "french_action_plan.xlsx",
            "fr",
            "Avancement N",
        )

        import_parsed_sheet(
            parsed_sheet=parsed,
            plan_year=self.plan_year,
            department=self.department,
        )

        item = ActionItem.objects.order_by("order").first()
        self.assertEqual(item.progress_rate, parsed.rows[0].progress_rate)
        self.assertEqual(
            item.measure_progress_rate,
            parsed.rows[0].progress_rate,
        )

    def test_repeated_objective_imports_as_one_action_with_multiple_measures(self):
        parsed = ParsedSheet(
            language="fr",
            sheet_name="Avancement 2026",
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
            rows=(
                ImportedActionRow(
                    source_row_number=8,
                    plan_type=ActionPlan.PlanType.ADVANCEMENT,
                    objective="Ameliorer la formation",
                    measure="Numeriser les inscriptions",
                    progress_rate=50,
                ),
                ImportedActionRow(
                    source_row_number=9,
                    plan_type=ActionPlan.PlanType.ADVANCEMENT,
                    objective="Ameliorer la formation",
                    measure="Former les equipes",
                    progress_rate=100,
                ),
            ),
        )

        result = import_parsed_sheet(
            parsed_sheet=parsed,
            plan_year=self.plan_year,
            department=self.department,
        )

        item = ActionItem.objects.get()
        self.assertEqual(result.created_items, 1)
        self.assertEqual(item.measures.count(), 2)
        self.assertEqual(item.measure_progress_rate, 75)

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
