from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from apps.actionplans.generation import generate_next_year_project_plan
from apps.actionplans.models import ActionPlan
from apps.actionplans.services import apply_workflow_action
from apps.actionplans.tests import factories
from apps.dashboard.metrics import completion_by_department
from apps.departments.models import Department


class DomainServiceRegressionTests(TestCase):
    def test_duplicate_plan_for_department_year_and_type_is_rejected(self):
        department = factories.department()
        plan_year = factories.plan_year()
        factories.action_plan(plan_year, department, ActionPlan.PlanType.ADVANCEMENT)

        with self.assertRaises(IntegrityError):
            factories.action_plan(plan_year, department, ActionPlan.PlanType.ADVANCEMENT)

    def test_submission_validation_collects_item_errors(self):
        department = factories.department()
        plan_year = factories.plan_year()
        plan = factories.action_plan(plan_year, department, ActionPlan.PlanType.ADVANCEMENT)
        factories.action_item(plan, objective="Objective", measure="Measure")

        with self.assertRaises(ValidationError) as context:
            plan.validate_ready_for_submission()

        self.assertIn("progress_rate", context.exception.message_dict)

    def test_completion_metric_treats_missing_progress_as_zero(self):
        department = factories.department()
        plan_year = factories.plan_year()
        plan = factories.action_plan(plan_year, department, ActionPlan.PlanType.ADVANCEMENT)
        factories.action_item(plan, order=1, progress_rate=50)
        factories.action_item(plan, order=2, progress_rate=None)
        admin = factories.user(username="metric-admin", role=get_user_model().Role.ADMIN)

        metrics = completion_by_department(plan_year=plan_year, actor=admin)

        self.assertEqual(metrics[0].average_completion, Decimal("25"))

    def test_generation_rolls_unfinished_advancement_into_project_plan(self):
        department = factories.department()
        plan_year = factories.plan_year()
        advancement = factories.action_plan(
            plan_year,
            department,
            ActionPlan.PlanType.ADVANCEMENT,
            status=ActionPlan.Status.VALIDATED,
        )
        item = factories.action_item(
            advancement,
            objective="Continue data integration",
            measure="Complete connector",
            progress_rate=40,
        )
        factories.indicator(item)
        actor = factories.user(
            username="generation-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=department,
        )

        project = generate_next_year_project_plan(
            plan_year=plan_year,
            department=department,
            actor=actor,
        )

        self.assertEqual(project.plan_type, ActionPlan.PlanType.PROJECT)
        self.assertEqual(project.items.count(), 1)
        self.assertEqual(project.items.get().objective, "Continue data integration")

    def test_workflow_submit_records_actor_without_changing_department(self):
        department = factories.department(Department.Code.GENERAL)
        plan_year = factories.plan_year()
        plan = factories.action_plan(plan_year, department, ActionPlan.PlanType.PROJECT)
        item = factories.action_item(plan, forecast="Forecast")
        factories.indicator(item)
        actor = factories.user(
            username="workflow-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=department,
        )

        apply_workflow_action(plan, action="submit", actor=actor)
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.SUBMITTED)
        self.assertEqual(plan.submitted_by, actor)
        self.assertEqual(plan.department, department)
