from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.actionplans.models import ActionItem, ActionPlan, Indicator, PlanYear
from apps.actionplans.services import submit_plan
from apps.departments.models import Department


class ActionPlanValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)

    def make_plan(self, plan_type):
        return ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=self.department,
            plan_type=plan_type,
        )

    def make_actor(self):
        return get_user_model().objects.create_user(
            username="contributor",
            password="password",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

    def test_empty_plan_cannot_be_submitted(self):
        plan = self.make_plan(ActionPlan.PlanType.ADVANCEMENT)

        with self.assertRaises(ValidationError) as context:
            plan.validate_ready_for_submission()

        self.assertIn("items", context.exception.message_dict)

    def test_bilan_requires_realization(self):
        plan = self.make_plan(ActionPlan.PlanType.BILAN)
        ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Objective",
            measure="Measure",
        )

        with self.assertRaises(ValidationError) as context:
            plan.validate_ready_for_submission()

        self.assertIn("realization", context.exception.message_dict)

    def test_advancement_requires_progress_rate(self):
        plan = self.make_plan(ActionPlan.PlanType.ADVANCEMENT)
        ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Objective",
            measure="Measure",
        )

        with self.assertRaises(ValidationError) as context:
            plan.validate_ready_for_submission()

        self.assertIn("progress_rate", context.exception.message_dict)

    def test_project_requires_forecast_and_indicator(self):
        plan = self.make_plan(ActionPlan.PlanType.PROJECT)
        ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Objective",
            measure="Measure",
        )

        with self.assertRaises(ValidationError) as context:
            plan.validate_ready_for_submission()

        self.assertIn("forecast", context.exception.message_dict)
        self.assertIn("indicators", context.exception.message_dict)

    def test_valid_project_can_be_submitted(self):
        plan = self.make_plan(ActionPlan.PlanType.PROJECT)
        item = ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Objective",
            measure="Measure",
            forecast="Forecast",
        )
        Indicator.objects.create(
            action_item=item,
            label="Indicator",
            value_type=Indicator.ValueType.NUMERIC,
            target_value=Decimal("10.00"),
        )

        submit_plan(plan, actor=self.make_actor())
        plan.refresh_from_db()

        self.assertEqual(plan.status, ActionPlan.Status.SUBMITTED)
