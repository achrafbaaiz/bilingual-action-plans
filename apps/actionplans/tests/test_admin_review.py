from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase

from apps.actionplans.models import ActionPlan, PlanYear
from apps.actionplans.review import (
    record_admin_review_decision,
    submitted_plans_for_admin_review,
)
from apps.departments.models import Department


class AdministrationReviewWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.other_department = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction planification",
            name_ar="مديرية التخطيط",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def make_plan(
        self,
        department,
        status=ActionPlan.Status.SUBMITTED,
        plan_type=ActionPlan.PlanType.ADVANCEMENT,
    ):
        return ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=department,
            plan_type=plan_type,
            status=status,
        )

    def test_admin_review_lists_submitted_plans_across_departments(self):
        submitted = self.make_plan(self.department)
        other_submitted = self.make_plan(self.other_department)
        self.make_plan(
            self.department,
            status=ActionPlan.Status.DRAFT,
            plan_type=ActionPlan.PlanType.PROJECT,
        )
        admin = self.make_user(username="admin", role=get_user_model().Role.ADMIN)

        plans = submitted_plans_for_admin_review(actor=admin)

        self.assertQuerySetEqual(
            plans.order_by("id"),
            [submitted, other_submitted],
            transform=lambda plan: plan,
        )

    def test_non_admin_cannot_list_all_submitted_plans(self):
        manager = self.make_user(
            username="manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.department,
        )

        with self.assertRaises(PermissionDenied):
            submitted_plans_for_admin_review(actor=manager)

    def test_admin_can_validate_submitted_plan(self):
        plan = self.make_plan(self.department)
        admin = self.make_user(username="decision-admin", role=get_user_model().Role.ADMIN)

        record_admin_review_decision(plan, actor=admin, decision="validate")
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.VALIDATED)
        self.assertEqual(plan.validated_by, admin)

    def test_admin_can_return_submitted_plan_with_reason(self):
        plan = self.make_plan(self.department)
        admin = self.make_user(username="return-admin", role=get_user_model().Role.ADMIN)

        record_admin_review_decision(
            plan,
            actor=admin,
            decision="return",
            reason="Missing attachment",
        )
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.RETURNED)
        self.assertEqual(plan.return_reason, "Missing attachment")
