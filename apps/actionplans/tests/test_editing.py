from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.actionplans.editing import (
    create_action_item,
    delete_action_item,
    update_action_item,
)
from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department


class ActionItemEditingTests(TestCase):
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

    def make_plan(self, status=ActionPlan.Status.DRAFT, department=None):
        return ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=department or self.department,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
            status=status,
        )

    def test_department_contributor_can_create_action_item(self):
        plan = self.make_plan()
        actor = self.make_user(
            username="contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        item = create_action_item(
            plan,
            actor=actor,
            objective="Objectif",
            measure="Mesure",
            progress_rate=10,
        )

        self.assertEqual(item.order, 1)
        self.assertEqual(plan.items.count(), 1)

    def test_department_contributor_can_update_returned_plan_item(self):
        plan = self.make_plan(status=ActionPlan.Status.RETURNED)
        item = ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Old",
            measure="Mesure",
            progress_rate=10,
        )
        actor = self.make_user(
            username="returned-editor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        update_action_item(item, actor=actor, objective="Updated")
        item.refresh_from_db()

        self.assertEqual(item.objective, "Updated")

    def test_rejects_edit_on_submitted_plan(self):
        plan = self.make_plan(status=ActionPlan.Status.SUBMITTED)
        actor = self.make_user(
            username="submitted-editor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        with self.assertRaises(ValidationError):
            create_action_item(
                plan,
                actor=actor,
                objective="Objectif",
                measure="Mesure",
            )

    def test_rejects_cross_department_edit(self):
        plan = self.make_plan(department=self.other_department)
        actor = self.make_user(
            username="outside-editor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        with self.assertRaises(PermissionDenied):
            create_action_item(
                plan,
                actor=actor,
                objective="Objectif",
                measure="Mesure",
            )

    def test_department_contributor_can_delete_draft_item(self):
        plan = self.make_plan()
        item = ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Objectif",
            measure="Mesure",
            progress_rate=10,
        )
        actor = self.make_user(
            username="delete-editor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        delete_action_item(item, actor=actor)

        self.assertFalse(ActionItem.objects.filter(pk=item.pk).exists())
