from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from apps.actionplans.models import ActionItem, ActionPlan, Indicator, PlanYear
from apps.departments.models import Department
from apps.reports.data import ReportFilters
from apps.reports.excel import EXCEL_CONTENT_TYPE, action_plans_workbook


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

    def workbook_for(self, actor, department=None):
        content = action_plans_workbook(
            filters=ReportFilters(plan_year=self.plan_year, department=department),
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

        self.assertEqual(len(workbook.sheetnames), 3)
        self.assertEqual(sheet.freeze_panes, "A2")
        self.assertEqual(sheet["E2"].value, "'=SUM(A1:A2)")
        self.assertIn("Completion", sheet["L2"].value)

    def test_department_filter_limits_exported_items(self):
        admin = self.make_user(
            username="excel-filter-admin",
            role=get_user_model().Role.ADMIN,
        )

        workbook = self.workbook_for(admin, department=self.general)
        sheet = workbook[workbook.sheetnames[2]]

        self.assertEqual(sheet.max_row, 2)
        self.assertEqual(sheet["A2"].value, "GENERAL")

    def test_contributor_export_is_department_scoped(self):
        contributor = self.make_user(
            username="excel-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        workbook = self.workbook_for(contributor)
        sheet = workbook[workbook.sheetnames[2]]

        self.assertEqual(sheet.max_row, 2)
        self.assertEqual(sheet["A2"].value, "GENERAL")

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
