from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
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

    def test_rejects_progress_above_one_hundred(self):
        item = ActionItem(
            action_plan=self.action_plan,
            order=1,
            objective="Objective",
            measure="Measure",
            progress_rate=Decimal("100.01"),
        )

        with self.assertRaises(ValidationError):
            item.full_clean()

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
