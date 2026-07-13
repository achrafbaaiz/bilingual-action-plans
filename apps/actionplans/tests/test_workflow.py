from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.actionplans.services import (
    archive_plan,
    return_plan,
    submit_plan,
    validate_plan,
)
from apps.departments.models import Department


class ActionPlanWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.general = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.planning = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction de la planification et des etudes",
            name_ar="مديرية التخطيط والدراسات",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)

    def make_plan(self, department=None, status=ActionPlan.Status.DRAFT):
        return ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=department or self.general,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
            status=status,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_contributor_can_submit_own_department_plan(self):
        plan = self.make_plan()
        ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Objective",
            measure="Measure",
            progress_rate=10,
        )
        actor = self.make_user(
            username="contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        submit_plan(plan, actor=actor)
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.SUBMITTED)
        self.assertEqual(plan.submitted_by, actor)
        self.assertIsNotNone(plan.submitted_at)

    def test_rejects_submit_outside_department(self):
        plan = self.make_plan(department=self.planning)
        actor = self.make_user(
            username="outside-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        with self.assertRaises(PermissionDenied):
            submit_plan(plan, actor=actor)

    def test_manager_can_validate_own_department_plan(self):
        plan = self.make_plan(status=ActionPlan.Status.SUBMITTED)
        actor = self.make_user(
            username="manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        validate_plan(plan, actor=actor)
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.VALIDATED)
        self.assertEqual(plan.validated_by, actor)
        self.assertIsNotNone(plan.validated_at)

    def test_manager_can_return_submitted_plan_with_reason(self):
        plan = self.make_plan(status=ActionPlan.Status.SUBMITTED)
        actor = self.make_user(
            username="return-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        return_plan(plan, actor=actor, reason="Add missing indicators")
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.RETURNED)
        self.assertEqual(plan.return_reason, "Add missing indicators")

    def test_rejects_return_without_reason(self):
        plan = self.make_plan(status=ActionPlan.Status.SUBMITTED)
        actor = self.make_user(
            username="no-reason-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        with self.assertRaises(ValidationError):
            return_plan(plan, actor=actor, reason=" ")

    def test_admin_can_archive_validated_plan(self):
        plan = self.make_plan(status=ActionPlan.Status.VALIDATED)
        actor = self.make_user(
            username="admin",
            role=get_user_model().Role.ADMIN,
        )

        archive_plan(plan, actor=actor)
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.ARCHIVED)

    def test_rejects_invalid_transition(self):
        plan = self.make_plan(status=ActionPlan.Status.DRAFT)
        actor = self.make_user(
            username="admin-invalid",
            role=get_user_model().Role.ADMIN,
        )

        with self.assertRaises(ValidationError):
            archive_plan(plan, actor=actor)
