from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from apps.actionplans.models import ActionItem, ActionMeasure, ActionPlan, PlanYear
from apps.departments.models import Department


class ActionItemModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.action_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.department,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )

    def test_creates_action_item_with_workbook_fields(self):
        item = ActionItem.objects.create(
            action_plan=self.action_plan,
            order=1,
            objective="Improve service delivery",
            measure="Deploy case tracking",
            forecast="System deployed",
            realization="Prototype completed",
            progress_rate=Decimal("50.00"),
            observations="On schedule",
            description="Operational improvement",
            source_row_number=12,
        )

        self.assertEqual(item.progress_rate, Decimal("50.00"))
        self.assertEqual(str(item), "1. Improve service delivery")

    def test_rejects_progress_below_zero(self):
        item = ActionItem(
            action_plan=self.action_plan,
            order=1,
            objective="Objective",
            measure="Measure",
            progress_rate=Decimal("-0.01"),
        )

        with self.assertRaises(ValidationError):
            item.full_clean()

    def test_accepts_progress_above_one_hundred_for_overachievement(self):
        item = ActionItem(
            action_plan=self.action_plan,
            order=1,
            objective="Objective",
            measure="Measure",
            progress_rate=Decimal("100.01"),
        )

        item.full_clean()

    def test_measure_progress_is_calculated_from_each_measure(self):
        item = ActionItem.objects.create(
            action_plan=self.action_plan,
            order=1,
            objective="Objective",
            measure="Legacy summary",
            progress_rate=Decimal("50.00"),
        )
        ActionMeasure.objects.create(
            action_item=item,
            order=1,
            description="First measure",
            progress_rate=Decimal("40.00"),
        )
        ActionMeasure.objects.create(
            action_item=item,
            order=2,
            description="Second measure",
            progress_rate=Decimal("80.00"),
        )

        self.assertEqual(item.effective_measure_progress_rate, Decimal("60.00"))

    def test_rejects_duplicate_order_for_same_plan(self):
        ActionItem.objects.create(
            action_plan=self.action_plan,
            order=1,
            objective="Objective",
            measure="Measure",
        )

        with self.assertRaises(IntegrityError):
            ActionItem.objects.create(
                action_plan=self.action_plan,
                order=1,
                objective="Another objective",
                measure="Another measure",
            )
