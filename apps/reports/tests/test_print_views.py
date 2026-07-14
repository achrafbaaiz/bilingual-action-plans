from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department


class PrintableReportViewTests(TestCase):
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
            progress_rate=10,
        )
        ActionItem.objects.create(
            action_plan=cls.planning_plan,
            order=1,
            objective="Planning objective",
            measure="Planning measure",
            progress_rate=90,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_print_view_requires_login(self):
        response = self.client.get(reverse("reports:action-plans-print"))

        self.assertEqual(response.status_code, 302)

    def test_print_view_is_department_scoped(self):
        contributor = self.make_user(
            username="print-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )
        self.client.force_login(contributor)

        response = self.client.get(
            reverse("reports:action-plans-print"),
            {"plan_year": self.plan_year.pk},
        )

        self.assertContains(response, "General objective")
        self.assertNotContains(response, "Planning objective")

    def test_arabic_mode_sets_rtl_document(self):
        admin = self.make_user(
            username="print-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(
            reverse("reports:action-plans-print"),
            {"plan_year": self.plan_year.pk, "mode": "ar"},
        )

        self.assertContains(response, '<html lang="ar" dir="rtl">')
        self.assertContains(response, "المديرية العامة")

    def test_bilingual_mode_marks_missing_translations(self):
        admin = self.make_user(
            username="print-bilingual-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(
            reverse("reports:action-plans-print"),
            {"plan_year": self.plan_year.pk, "mode": "bilingual"},
        )

        self.assertContains(response, "Direction generale")
        self.assertContains(response, "المديرية العامة")
        self.assertContains(response, "Non disponible")

    def test_print_stylesheet_hides_controls_for_print(self):
        stylesheet = (
            Path(settings.BASE_DIR) / "apps/reports/static/reports/css/print.css"
        ).read_text()

        self.assertIn("@media print", stylesheet)
        self.assertIn(".print-control", stylesheet)
