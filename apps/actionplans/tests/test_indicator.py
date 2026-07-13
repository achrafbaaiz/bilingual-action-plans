from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.actionplans.models import ActionItem, ActionPlan, Indicator, PlanYear
from apps.departments.models import Department


class IndicatorModelTests(TestCase):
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
        cls.action_item = ActionItem.objects.create(
            action_plan=cls.action_plan,
            order=1,
            objective="Improve service delivery",
            measure="Deploy case tracking",
        )

    def test_creates_numeric_indicator(self):
        indicator = Indicator.objects.create(
            action_item=self.action_item,
            label="Completion rate",
            value_type=Indicator.ValueType.NUMERIC,
            unit="%",
            baseline_value=Decimal("10.00"),
            target_value=Decimal("80.00"),
            achieved_value=Decimal("50.00"),
        )

        self.assertEqual(str(indicator), "Completion rate")
        self.assertEqual(self.action_item.indicators.count(), 1)

    def test_creates_text_indicator(self):
        indicator = Indicator(
            action_item=self.action_item,
            label="Qualitative status",
            value_type=Indicator.ValueType.TEXT,
            text_value="Reviewed by the department",
        )

        indicator.full_clean()

    def test_numeric_indicator_requires_numeric_value(self):
        indicator = Indicator(
            action_item=self.action_item,
            label="Completion rate",
            value_type=Indicator.ValueType.NUMERIC,
            unit="%",
        )

        with self.assertRaises(ValidationError):
            indicator.full_clean()

    def test_text_indicator_requires_text_value(self):
        indicator = Indicator(
            action_item=self.action_item,
            label="Qualitative status",
            value_type=Indicator.ValueType.TEXT,
        )

        with self.assertRaises(ValidationError):
            indicator.full_clean()

    def test_action_item_supports_multiple_indicators(self):
        Indicator.objects.create(
            action_item=self.action_item,
            label="Completion rate",
            value_type=Indicator.ValueType.NUMERIC,
            target_value=Decimal("80.00"),
        )
        Indicator.objects.create(
            action_item=self.action_item,
            label="Budget execution",
            value_type=Indicator.ValueType.NUMERIC,
            target_value=Decimal("100000.00"),
            unit="MAD",
        )

        self.assertEqual(self.action_item.indicators.count(), 2)
