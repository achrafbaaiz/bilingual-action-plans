from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department
from apps.reports.bilingual import BILINGUAL_TEXT_CONTENT_TYPE, bilingual_action_plan_text
from apps.reports.data import ReportFilters


class BilingualReportTests(TestCase):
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
        ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=1,
            objective="General objective",
            measure="General measure",
        )
        ActionItem.objects.create(
            action_plan=cls.planning_plan,
            order=1,
            objective="Planning objective",
            measure="Planning measure",
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_bilingual_report_contains_corresponding_sections(self):
        admin = self.make_user(
            username="bilingual-admin",
            role=get_user_model().Role.ADMIN,
        )

        content = bilingual_action_plan_text(
            filters=ReportFilters(plan_year=self.plan_year),
            actor=admin,
        )

        self.assertIn("Direction (FR): Direction generale", content)
        self.assertIn("المديرية (AR): المديرية العامة", content)
        self.assertIn("Objectif (FR): General objective", content)
        self.assertIn("الهدف (AR): Non disponible", content)

    def test_bilingual_report_is_department_scoped(self):
        contributor = self.make_user(
            username="bilingual-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        content = bilingual_action_plan_text(
            filters=ReportFilters(plan_year=self.plan_year),
            actor=contributor,
        )

        self.assertIn("General objective", content)
        self.assertNotIn("Planning objective", content)

    def test_bilingual_view_returns_text_attachment(self):
        admin = self.make_user(
            username="bilingual-view-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(
            reverse("reports:action-plans-bilingual"),
            {"plan_year": self.plan_year.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], BILINGUAL_TEXT_CONTENT_TYPE)
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="action-plans-bilingual-2026.txt"',
        )
        self.assertIn("تقرير ثنائي اللغة", response.content.decode())
