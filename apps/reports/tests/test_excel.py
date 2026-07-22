from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from apps.actionplans.models import (
    ActionItem,
    ActionItemExtraField,
    ActionMeasure,
    ActionPlan,
    Indicator,
    PlanYear,
)
from apps.departments.models import Department
from apps.reports.data import ReportFilters
from apps.reports.excel import (
    EXCEL_CONTENT_TYPE,
    action_item_workbook,
    action_plans_workbook,
)


class ActionPlansExcelExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.general = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.planning = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction planification",
            name_ar="مديرية التخطيط",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        cls.general_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.general,
            plan_type=ActionPlan.PlanType.PROJECT,
        )
        cls.planning_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.planning,
            plan_type=ActionPlan.PlanType.PROJECT,
        )
        cls.general_item = ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=1,
            objective="=SUM(A1:A2)",
            measure="Measure",
            forecast="Forecast",
            progress_rate=25,
        )
        Indicator.objects.create(
            action_item=cls.general_item,
            label="Completion",
            target_value=100,
        )
        ActionItemExtraField.objects.create(
            action_item=cls.general_item,
            label="Partner",
            value="University A",
            order=1,
        )
        ActionMeasure.objects.create(
            action_item=cls.general_item,
            order=1,
            description="Prepare the files",
            progress_rate=30,
        )
        ActionMeasure.objects.create(
            action_item=cls.general_item,
            order=2,
            description="Exceed the target",
            progress_rate=130,
        )
        cls.planning_item = ActionItem.objects.create(
            action_plan=cls.planning_plan,
            order=1,
            objective="Planning objective",
            measure="Planning measure",
            forecast="Planning forecast",
            progress_rate=50,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def workbook_for(self, actor, department=None, plan_type=None):
        content = action_plans_workbook(
            filters=ReportFilters(
                plan_year=self.plan_year,
                department=department,
                plan_type=plan_type,
            ),
            actor=actor,
        )
        return load_workbook(BytesIO(content))

    def test_workbook_contains_plan_type_sheets_and_safe_values(self):
        admin = self.make_user(
            username="excel-admin",
            role=get_user_model().Role.ADMIN,
        )

        workbook = self.workbook_for(admin)
        sheet = workbook[workbook.sheetnames[2]]
        values = [cell.value for row in sheet.iter_rows() for cell in row]
        objective_cell = next(
            cell
            for row in sheet.iter_rows()
            for cell in row
            if cell.value == "'=SUM(A1:A2)"
        )
        first_measure_row = objective_cell.row

        self.assertEqual(len(workbook.sheetnames), 3)
        self.assertEqual(sheet.freeze_panes, "A8")
        self.assertEqual(sheet.cell(first_measure_row, 3).value, "Prepare the files")
        self.assertEqual(sheet.cell(first_measure_row + 1, 3).value, "Exceed the target")
        self.assertEqual(sheet.cell(first_measure_row, 4).value, "Completion")
        self.assertEqual(sheet.cell(first_measure_row, 5).value, 100)
        self.assertIn("GENERAL · Direction generale", values)
        self.assertIn("PLANNING · Direction planification", values)
        self.assertIn("Partner", values)
        self.assertIn("University A", values)
        self.assertFalse(sheet.sheet_view.showGridLines)
        self.assertIsNotNone(sheet.print_area)

    def test_department_filter_limits_exported_items(self):
        admin = self.make_user(
            username="excel-filter-admin",
            role=get_user_model().Role.ADMIN,
        )

        workbook = self.workbook_for(admin, department=self.general)
        sheet = workbook[workbook.sheetnames[2]]
        values = [cell.value for row in sheet.iter_rows() for cell in row]

        self.assertIn("'=SUM(A1:A2)", values)
        self.assertNotIn("Planning objective", values)

    def test_contributor_export_is_department_scoped(self):
        contributor = self.make_user(
            username="excel-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        workbook = self.workbook_for(contributor)
        sheet = workbook[workbook.sheetnames[2]]
        values = [cell.value for row in sheet.iter_rows() for cell in row]

        self.assertIn("'=SUM(A1:A2)", values)
        self.assertNotIn("Planning objective", values)

    def test_excel_view_returns_attachment(self):
        admin = self.make_user(
            username="excel-view-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(
            reverse("reports:action-plans-excel"),
            {"plan_year": self.plan_year.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], EXCEL_CONTENT_TYPE)
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="action-plans-2026.xlsx"',
        )
        workbook = load_workbook(BytesIO(response.content))
        self.assertEqual(len(workbook.sheetnames), 3)

    def test_period_excel_view_returns_one_official_sheet(self):
        admin = self.make_user(
            username="excel-period-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(
            reverse("reports:action-plans-excel"),
            {
                "plan_year": self.plan_year.pk,
                "plan_type": ActionPlan.PlanType.PROJECT,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="programmation-2027.xlsx"',
        )
        workbook = load_workbook(BytesIO(response.content))
        self.assertEqual(len(workbook.sheetnames), 1)
        self.assertEqual(workbook.active["B7"].value, "Objectifs fixés pour l’année 2027")

    def test_individual_workbook_contains_the_complete_action_file(self):
        content = action_item_workbook(item=self.general_item, language="fr")

        workbook = load_workbook(BytesIO(content))
        sheet = workbook.active
        values = [cell.value for row in sheet.iter_rows() for cell in row]

        self.assertEqual(len(workbook.sheetnames), 1)
        self.assertEqual(sheet.title, "Projet 2027")
        self.assertEqual(
            sheet["A3"].value,
            "Programme d’action institutionnel au titre de l’année 2027",
        )
        self.assertEqual(sheet["B7"].value, "Objectifs fixés pour l’année 2027")
        self.assertEqual(sheet["B8"].value, "'=SUM(A1:A2)")
        self.assertEqual(sheet["C8"].value, "Prepare the files")
        self.assertEqual(sheet["C9"].value, "Exceed the target")
        self.assertEqual(sheet["D8"].value, "Completion")
        self.assertEqual(sheet["E8"].value, 100)
        self.assertIn("A8:A9", {str(cell_range) for cell_range in sheet.merged_cells})
        self.assertIn("B8:B9", {str(cell_range) for cell_range in sheet.merged_cells})
        self.assertIn(0.3, values)
        self.assertIn(1.3, values)
        self.assertIn("Completion", values)
        self.assertIn(100, values)
        self.assertIn("Partner", values)
        self.assertIn("University A", values)
        self.assertFalse(sheet.sheet_view.showGridLines)
        self.assertEqual(sheet.page_setup.paperSize, 9)
        self.assertIsNotNone(sheet.print_area)

    def test_individual_advancement_uses_the_institutional_columns(self):
        plan = ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=self.general,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        item = ActionItem.objects.create(
            action_plan=plan,
            order=3,
            objective="Suivre le programme annuel",
            measure="Mesure historique",
            description="Travaux realises au premier semestre",
            observations="Maintenir le rythme",
            progress_rate=45,
            measure_progress_rate=45,
        )
        ActionMeasure.objects.create(
            action_item=item,
            order=1,
            description="Consolider les livrables",
            progress_rate=45,
        )

        workbook = load_workbook(
            BytesIO(action_item_workbook(item=item, language="fr"))
        )
        sheet = workbook.active

        self.assertEqual(sheet.title, "Avancement 2026")
        self.assertEqual(
            sheet["A3"].value,
            "État d’avancement du programme d’action institutionnel au titre de "
            "l’année 2026",
        )
        self.assertEqual(sheet["C7"].value, "Programme d’action - Mesures et actions entreprises")
        self.assertEqual(sheet["D8"].value, "Travaux realises au premier semestre")
        self.assertEqual(sheet["E8"].value, 0.45)
        self.assertEqual(sheet["E8"].number_format, "0.00%")
        self.assertEqual(sheet["F8"].value, "Maintenir le rythme")

    def test_individual_bilan_uses_the_institutional_columns(self):
        plan = ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=self.general,
            plan_type=ActionPlan.PlanType.BILAN,
        )
        item = ActionItem.objects.create(
            action_plan=plan,
            order=4,
            objective="Evaluer les realisations",
            measure="Mesure historique",
            progress_rate=60,
            measure_progress_rate=60,
            observations="Resultat consolide",
        )
        ActionMeasure.objects.create(
            action_item=item,
            order=1,
            description="Verifier les engagements",
            progress_rate=60,
        )
        Indicator.objects.create(
            action_item=item,
            label="Taux de realisation",
        )

        workbook = load_workbook(
            BytesIO(action_item_workbook(item=item, language="fr"))
        )
        sheet = workbook.active

        self.assertEqual(sheet.title, "Bilan 2025")
        self.assertEqual(
            tuple(sheet.cell(row=7, column=column).value for column in range(2, 8)),
            (
                "Objectif",
                "Mesures prises",
                "Indicateur de suivi",
                "Prévisions",
                "Réalisations",
                "Observations",
            ),
        )
        self.assertEqual(sheet["D8"].value, "Taux de realisation")
        self.assertEqual(sheet["E8"].value, 1)
        self.assertEqual(sheet["F8"].value, 0.6)
        self.assertEqual(sheet["E8"].number_format, "0.00%")
        self.assertEqual(sheet["F8"].number_format, "0.00%")

    def test_individual_arabic_workbook_is_right_to_left(self):
        workbook = load_workbook(
            BytesIO(action_item_workbook(item=self.general_item, language="ar"))
        )
        sheet = workbook.active

        self.assertEqual(sheet.title, "مشروع 2027")
        self.assertTrue(sheet.sheet_view.rightToLeft)
        self.assertEqual(sheet["A7"].value, "الرقم")
        self.assertEqual(sheet["C7"].value, "التدابير والإجراءات العملية")
