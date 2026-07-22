from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department


class ReportTranslationRtlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        cls.plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.department,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        ActionItem.objects.create(
            action_plan=cls.plan,
            order=1,
            objective="Objectif",
            measure="Mesure",
            progress_rate=50,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_arabic_print_report_uses_rtl_and_translated_labels(self):
        admin = self.make_user(
            username="rtl-report-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(
            reverse("reports:action-plans-print"),
            {
                "plan_year": self.plan_year.pk,
                "plan_type": ActionPlan.PlanType.ADVANCEMENT,
                "mode": "ar",
            },
        )

        self.assertContains(response, '<html lang="ar" dir="rtl">')
        self.assertContains(response, "حالة تقدم برنامج العمل")
        self.assertContains(response, "المديرية العامة")

    def test_validation_messages_are_localized(self):
        with translation.override("ar"):
            self.assertEqual(
                gettext("Current year must be between 2000 and 2100."),
                "يجب أن تكون السنة الحالية بين 2000 و2100.",
            )
