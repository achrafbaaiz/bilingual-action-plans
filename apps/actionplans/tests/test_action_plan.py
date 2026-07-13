from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from apps.actionplans.models import ActionPlan, PlanYear
from apps.departments.models import Department


class ActionPlanModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )

    def test_creates_draft_action_plan(self):
        plan = ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=self.department,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )

        self.assertEqual(plan.status, ActionPlan.Status.DRAFT)
        self.assertIn("Direction generale", str(plan))

    def test_rejects_duplicate_plan_for_cycle_department_and_type(self):
        ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=self.department,
            plan_type=ActionPlan.PlanType.PROJECT,
        )

        with self.assertRaises(IntegrityError):
            ActionPlan.objects.create(
                plan_year=self.plan_year,
                department=self.department,
                plan_type=ActionPlan.PlanType.PROJECT,
            )

    def test_submitted_timestamp_requires_submitter(self):
        plan = ActionPlan(
            plan_year=self.plan_year,
            department=self.department,
            plan_type=ActionPlan.PlanType.BILAN,
            submitted_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            plan.full_clean()

    def test_validated_timestamp_requires_validator(self):
        plan = ActionPlan(
            plan_year=self.plan_year,
            department=self.department,
            plan_type=ActionPlan.PlanType.BILAN,
            validated_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            plan.full_clean()

    def test_accepts_submitter_and_validator_metadata(self):
        user = get_user_model().objects.create_user(
            username="validator",
            password="password",
        )
        plan = ActionPlan(
            plan_year=self.plan_year,
            department=self.department,
            plan_type=ActionPlan.PlanType.BILAN,
            submitted_by=user,
            submitted_at=timezone.now(),
            validated_by=user,
            validated_at=timezone.now(),
        )

        plan.full_clean()
