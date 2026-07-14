from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.ai_generation.summaries import generate_report_summary
from apps.departments.models import Department


class ReportSummaryGenerationTests(TestCase):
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
            status=ActionPlan.Status.SUBMITTED,
        )
        cls.planning_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.planning,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
            status=ActionPlan.Status.SUBMITTED,
        )
        ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=1,
            objective="General",
            measure="General",
            progress_rate=50,
        )
        ActionItem.objects.create(
            action_plan=cls.planning_plan,
            order=1,
            objective="Planning",
            measure="Planning",
            progress_rate=10,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_generates_summary_from_scoped_metrics_context(self):
        contributor = self.make_user(
            username="summary-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        def provider(prompt):
            self.assertEqual(prompt.kind, "report_summary")
            self.assertIn("'department': 'GENERAL'", prompt.user)
            self.assertNotIn("'department': 'PLANNING'", prompt.user)
            return {
                "summary": "Draft summary based on supplied metrics.",
                "source_references": ["completion_by_department"],
                "uncertainties": [],
            }

        summary = generate_report_summary(
            actor=contributor,
            plan_year=self.plan_year,
            language="fr",
            audience="manager",
            provider=provider,
        )

        self.assertEqual(summary.summary, "Draft summary based on supplied metrics.")
        self.assertEqual(summary.source_scope, {"plan_year": 2026})
        self.assertEqual(summary.source_references, ("completion_by_department",))
        self.assertTrue(summary.generated_at)

    def test_invalid_summary_response_is_rejected(self):
        admin = self.make_user(
            username="summary-admin",
            role=get_user_model().Role.ADMIN,
        )

        with self.assertRaises(ValidationError):
            generate_report_summary(
                actor=admin,
                plan_year=self.plan_year,
                language="fr",
                audience="admin",
                provider=lambda prompt: {"summary": ""},
            )
