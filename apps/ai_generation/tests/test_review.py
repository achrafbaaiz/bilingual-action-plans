from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.actionplans.models import ActionPlan, PlanYear
from apps.ai_generation.models import AIGenerationProposal
from apps.ai_generation.review import (
    accept_generated_proposal,
    record_generated_proposal,
    reject_generated_proposal,
)
from apps.departments.models import Department


class AIGenerationReviewWorkflowTests(TestCase):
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
            plan_type=ActionPlan.PlanType.PROJECT,
            status=ActionPlan.Status.DRAFT,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_records_generated_proposal_as_pending(self):
        generator = self.make_user(
            username="proposal-generator",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        proposal = record_generated_proposal(
            actor=generator,
            kind=AIGenerationProposal.Kind.ACTION_PLAN_DRAFT,
            prompt_version="2026.07.v1",
            generated_payload={"items": [{"objective": "Draft"}]},
        )

        self.assertEqual(proposal.status, AIGenerationProposal.Status.PENDING)
        self.assertEqual(proposal.generated_by, generator)
        self.assertIsNone(proposal.accepted_payload)

    def test_acceptance_records_reviewer_and_edited_payload(self):
        generator = self.make_user(
            username="accept-generator",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )
        reviewer = self.make_user(
            username="accept-reviewer",
            role=get_user_model().Role.ADMIN,
        )
        proposal = record_generated_proposal(
            actor=generator,
            kind=AIGenerationProposal.Kind.REPORT_SUMMARY,
            prompt_version="2026.07.v1",
            generated_payload={"summary": "Original"},
        )

        accepted = accept_generated_proposal(
            proposal=proposal,
            reviewer=reviewer,
            accepted_payload={"summary": "Edited by human"},
        )

        self.assertEqual(accepted.status, AIGenerationProposal.Status.ACCEPTED)
        self.assertEqual(accepted.reviewed_by, reviewer)
        self.assertEqual(accepted.accepted_payload["summary"], "Edited by human")
        self.assertTrue(accepted.reviewed_at)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.status, ActionPlan.Status.DRAFT)

    def test_rejection_requires_reason_and_keeps_acceptance_empty(self):
        generator = self.make_user(
            username="reject-generator",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )
        reviewer = self.make_user(
            username="reject-reviewer",
            role=get_user_model().Role.ADMIN,
        )
        proposal = record_generated_proposal(
            actor=generator,
            kind=AIGenerationProposal.Kind.REPORT_SUMMARY,
            prompt_version="2026.07.v1",
            generated_payload={"summary": "Original"},
        )

        rejected = reject_generated_proposal(
            proposal=proposal,
            reviewer=reviewer,
            reason="Not grounded enough",
        )

        self.assertEqual(rejected.status, AIGenerationProposal.Status.REJECTED)
        self.assertEqual(rejected.accepted_payload, None)
        self.assertEqual(rejected.rejection_reason, "Not grounded enough")

    def test_reviewed_proposal_cannot_be_reviewed_again(self):
        user = self.make_user(
            username="double-reviewer",
            role=get_user_model().Role.ADMIN,
        )
        proposal = record_generated_proposal(
            actor=user,
            kind=AIGenerationProposal.Kind.REPORT_SUMMARY,
            prompt_version="2026.07.v1",
            generated_payload={"summary": "Original"},
        )
        reject_generated_proposal(proposal=proposal, reviewer=user, reason="No")

        with self.assertRaises(ValidationError):
            accept_generated_proposal(
                proposal=proposal,
                reviewer=user,
                accepted_payload={"summary": "Edited"},
            )
