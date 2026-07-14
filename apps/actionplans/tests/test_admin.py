from django.contrib import admin
from django.test import TestCase

from apps.actionplans.admin import (
    ActionItemAdmin,
    ActionItemAdminForm,
    ActionPlanAdmin,
    PlanYearAdmin,
)
from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department


class ActionPlanAdminUsabilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )

    def test_action_plan_admin_uses_searchable_year_and_department_fields(self):
        model_admin = ActionPlanAdmin(ActionPlan, admin.site)

        self.assertEqual(model_admin.autocomplete_fields, ("plan_year", "department"))
        self.assertIn("plan_year__current_year", model_admin.search_fields)

    def test_action_item_admin_uses_searchable_action_plan_field(self):
        model_admin = ActionItemAdmin(ActionItem, admin.site)

        self.assertEqual(model_admin.autocomplete_fields, ("action_plan",))

    def test_plan_year_admin_supports_year_search(self):
        model_admin = PlanYearAdmin(PlanYear, admin.site)

        self.assertIn("current_year", model_admin.search_fields)

    def test_action_item_form_can_create_missing_action_plan_from_year(self):
        form = ActionItemAdminForm(
            data={
                "planning_year": "2026",
                "department": self.department.pk,
                "plan_type": ActionPlan.PlanType.PROJECT,
                "order": "1",
                "objective": "Objective",
                "measure": "Measure",
                "progress_rate": "25",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        item = form.save()

        self.assertEqual(item.action_plan.plan_year.current_year, 2026)
        self.assertEqual(item.action_plan.department, self.department)
        self.assertEqual(item.action_plan.plan_type, ActionPlan.PlanType.PROJECT)

    def test_action_item_form_requires_existing_or_auto_created_plan_data(self):
        form = ActionItemAdminForm(
            data={
                "order": "1",
                "objective": "Objective",
                "measure": "Measure",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("__all__", form.errors)
