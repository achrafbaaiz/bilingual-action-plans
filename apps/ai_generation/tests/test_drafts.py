from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.actionplans.models import ActionItem
from apps.ai_generation.drafts import generate_draft_action_plan
from apps.departments.models import Department


class DraftActionPlanGenerationTests(TestCase):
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

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def provider(self, prompt):
        self.assertEqual(prompt.kind, "action_plan_draft")
        self.assertIn("Direction generale", prompt.user)
        return {
            "items": [
                {
                    "objective": "Improve reporting",
                    "measure": "Publish monthly dashboard",
                    "rationale": "Source row 4",
                }
            ],
            "uncertainties": ["Budget not supplied"],
            "source_references": ["row:4"],
        }

    def test_generates_editable_proposal_without_saving_actions(self):
        contributor = self.make_user(
            username="draft-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        proposal = generate_draft_action_plan(
            actor=contributor,
            department=self.general,
            year=2027,
            language="fr",
            source_context=[{"row": 4, "progress_rate": 50}],
            provider=self.provider,
        )

        self.assertEqual(proposal.items[0].objective, "Improve reporting")
        self.assertEqual(proposal.source_references, ("row:4",))
        self.assertEqual(ActionItem.objects.count(), 0)

    def test_rejects_cross_department_generation(self):
        contributor = self.make_user(
            username="draft-cross-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        with self.assertRaises(PermissionDenied):
            generate_draft_action_plan(
                actor=contributor,
                department=self.planning,
                year=2027,
                language="fr",
                source_context=[],
                provider=self.provider,
            )

    def test_invalid_provider_response_is_rejected(self):
        admin = self.make_user(
            username="draft-admin",
            role=get_user_model().Role.ADMIN,
        )

        with self.assertRaises(ValidationError):
            generate_draft_action_plan(
                actor=admin,
                department=self.general,
                year=2027,
                language="fr",
                source_context=[],
                provider=lambda prompt: {"items": []},
            )
