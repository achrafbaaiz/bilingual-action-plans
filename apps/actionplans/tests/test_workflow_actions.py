from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.actionplans.services import apply_workflow_action
from apps.departments.models import Department


class WorkflowActionFacadeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def make_plan(self, status=ActionPlan.Status.DRAFT):
        return ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=self.department,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
            status=status,
        )

    def test_applies_submit_and_validate_workflow_actions(self):
        plan = self.make_plan()
        ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Objective",
            measure="Measure",
            progress_rate=20,
        )
        contributor = self.make_user(
            username="submitter",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )
        manager = self.make_user(
            username="validator",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.department,
        )

        apply_workflow_action(plan, action="submit", actor=contributor)
        plan.refresh_from_db()
        apply_workflow_action(plan, action="validate", actor=manager)
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.VALIDATED)
        self.assertEqual(plan.validated_by, manager)

    def test_applies_return_action_with_reason(self):
        plan = self.make_plan(status=ActionPlan.Status.SUBMITTED)
        manager = self.make_user(
            username="returner",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.department,
        )

        apply_workflow_action(
            plan,
            action="return",
            actor=manager,
            reason="Missing progress",
        )
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.RETURNED)
        self.assertEqual(plan.return_reason, "Missing progress")

    def test_rejects_unknown_workflow_action(self):
        plan = self.make_plan()
        actor = self.make_user(
            username="unknown",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        with self.assertRaises(ValidationError):
            apply_workflow_action(plan, action="publish", actor=actor)
