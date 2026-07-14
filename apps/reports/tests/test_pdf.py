from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department
from apps.reports.data import ReportFilters
from apps.reports.pdf import PDF_CONTENT_TYPE, action_plans_pdf


class ActionPlansPdfExportTests(TestCase):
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
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        cls.planning_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.planning,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=1,
            objective="General objective",
            measure="General measure",
            progress_rate=20,
        )
        ActionItem.objects.create(
            action_plan=cls.planning_plan,
            order=1,
            objective="Planning objective",
            measure="Planning measure",
            progress_rate=80,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_pdf_export_returns_valid_pdf_bytes(self):
        admin = self.make_user(
            username="pdf-admin",
            role=get_user_model().Role.ADMIN,
        )

        content = action_plans_pdf(
            filters=ReportFilters(plan_year=self.plan_year),
            actor=admin,
        )

        self.assertTrue(content.startswith(b"%PDF-1.4"))
        self.assertIn(b"General objective", content)
        self.assertIn(b"Planning objective", content)
        self.assertTrue(content.rstrip().endswith(b"%%EOF"))

    def test_pdf_export_is_department_scoped(self):
        contributor = self.make_user(
            username="pdf-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        content = action_plans_pdf(
            filters=ReportFilters(plan_year=self.plan_year),
            actor=contributor,
        )

        self.assertIn(b"General objective", content)
        self.assertNotIn(b"Planning objective", content)

    def test_pdf_view_returns_attachment(self):
        admin = self.make_user(
            username="pdf-view-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(
            reverse("reports:action-plans-pdf"),
            {"plan_year": self.plan_year.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], PDF_CONTENT_TYPE)
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="action-plans-2026.pdf"',
        )
        self.assertTrue(response.content.startswith(b"%PDF-1.4"))
