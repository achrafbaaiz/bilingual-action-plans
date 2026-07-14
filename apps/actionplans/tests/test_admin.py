from django.contrib import admin
from django.test import TestCase

from apps.actionplans.admin import ActionItemAdmin, ActionPlanAdmin, PlanYearAdmin
from apps.actionplans.models import ActionItem, ActionPlan, PlanYear


class ActionPlanAdminUsabilityTests(TestCase):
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
