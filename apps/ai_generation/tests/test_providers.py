from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.ai_generation.drafts import generate_draft_action_plan
from apps.ai_generation.providers import (
    AIProviderDisabled,
    AIProviderError,
    DisabledAIProvider,
    FakeAIProvider,
    get_ai_provider,
)
from apps.ai_generation.summaries import generate_report_summary
from apps.departments.models import Department


class AIProviderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.department,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Objective",
            measure="Measure",
            progress_rate=50,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_disabled_provider_fails_safely(self):
        provider = DisabledAIProvider()

        with self.assertRaises(AIProviderDisabled):
            provider.generate(object())

    @override_settings(AI_GENERATION_PROVIDER="disabled")
    def test_registry_returns_disabled_provider_by_default(self):
        self.assertIsInstance(get_ai_provider(), DisabledAIProvider)

    @override_settings(AI_GENERATION_PROVIDER="unknown")
    def test_registry_rejects_unknown_provider(self):
        with self.assertRaises(AIProviderError):
            get_ai_provider()

    def test_draft_service_runs_against_fake_provider(self):
        user = self.make_user(
            username="provider-draft-user",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )
        provider = FakeAIProvider(
            {
                "items": [
                    {
                        "objective": "Generated objective",
                        "measure": "Generated measure",
                        "rationale": "Source",
                    }
                ],
                "uncertainties": [],
                "source_references": ["row:1"],
            },
            usage={"input_tokens": 10},
        )

        proposal = generate_draft_action_plan(
            actor=user,
            department=self.department,
            year=2027,
            language="fr",
            source_context=[{"row": 1}],
            provider=provider,
        )

        self.assertEqual(proposal.items[0].objective, "Generated objective")
        self.assertEqual(len(provider.prompts), 1)

    def test_summary_service_runs_against_fake_provider(self):
        user = self.make_user(
            username="provider-summary-user",
            role=get_user_model().Role.ADMIN,
        )
        provider = FakeAIProvider(
            {
                "summary": "Generated summary.",
                "source_references": ["metric:completion"],
                "uncertainties": [],
            }
        )

        summary = generate_report_summary(
            actor=user,
            plan_year=self.plan_year,
            language="fr",
            audience="admin",
            provider=provider,
        )

        self.assertEqual(summary.summary, "Generated summary.")
        self.assertEqual(provider.prompts[0].kind, "report_summary")
