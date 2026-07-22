from datetime import date
from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from openpyxl import load_workbook

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department
from apps.reports.data import ReportFilters
from apps.reports.excel import action_plans_workbook
from apps.reports.pdf import action_plans_pdf


class ExportFormattingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.general = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        cls.plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.general,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        ActionItem.objects.create(
            action_plan=cls.plan,
            order=1,
            objective="Objectif avec accent é",
            measure="إجراء عربي",
            progress_rate=25,
            deadline=date(2026, 7, 14),
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_arabic_excel_uses_rtl_reading_order_and_formats(self):
        admin = self.make_user(
            username="format-admin",
            role=get_user_model().Role.ADMIN,
        )

        content = action_plans_workbook(
            filters=ReportFilters(
                plan_year=self.plan_year,
                plan_type=ActionPlan.PlanType.ADVANCEMENT,
            ),
            actor=admin,
            language="ar",
        )
        workbook = load_workbook(BytesIO(content))
        sheet = workbook.active

        self.assertTrue(sheet.sheet_view.rightToLeft)
        self.assertEqual(sheet["B8"].alignment.readingOrder, 2)
        self.assertEqual(sheet["B8"].font.name, "Noto Sans Arabic")
        self.assertEqual(sheet["E8"].value, 0.25)
        self.assertEqual(sheet["E8"].number_format, "0.00%")
        self.assertEqual(sheet.page_setup.orientation, "landscape")
        self.assertIsNotNone(sheet.print_area)

    def test_pdf_export_declares_arabic_print_fallback(self):
        admin = self.make_user(
            username="format-pdf-admin",
            role=get_user_model().Role.ADMIN,
        )

        content = action_plans_pdf(
            filters=ReportFilters(plan_year=self.plan_year),
            actor=admin,
        )

        self.assertIn(b"Arabic text is best reviewed", content)
