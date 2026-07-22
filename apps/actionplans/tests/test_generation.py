from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.actionplans.generation import generate_next_year_project_plan
from apps.actionplans.models import (
    ActionItem,
    ActionItemExtraField,
    ActionPlan,
    AuditEvent,
    Indicator,
    PlanYear,
)
from apps.departments.models import Department


class NextYearProjectGenerationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.other_department = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction de la planification",
            name_ar="مديرية التخطيط",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def make_plan(self, plan_type):
        return ActionPlan.objects.create(
            plan_year=self.plan_year,
            department=self.department,
            plan_type=plan_type,
        )

    def test_generates_project_plan_from_unfinished_advancement_items(self):
        advancement = self.make_plan(ActionPlan.PlanType.ADVANCEMENT)
        source_item = ActionItem.objects.create(
            action_plan=advancement,
            order=1,
            objective="Moderniser le suivi",
            measure="Collecte mensuelle",
            forecast="Collecter les indicateurs",
            progress_rate=40,
            observations="En cours",
        )
        ActionItemExtraField.objects.create(
            action_item=source_item,
            label="Partner",
            value="University A",
            order=1,
        )
        ActionItem.objects.create(
            action_plan=advancement,
            order=2,
            objective="Termine",
            measure="Action terminee",
            progress_rate=100,
        )
        actor = self.make_user(
            username="manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.department,
        )

        project = generate_next_year_project_plan(
            plan_year=self.plan_year,
            department=self.department,
            actor=actor,
        )

        self.assertEqual(project.plan_type, ActionPlan.PlanType.PROJECT)
        self.assertEqual(project.items.count(), 1)
        item = project.items.get()
        self.assertEqual(item.objective, "Moderniser le suivi")
        self.assertEqual(item.forecast, "Collecter les indicateurs")
        self.assertEqual(item.indicators.get().label, "Taux de réalisation")
        self.assertEqual(item.carried_from, source_item)
        self.assertEqual(item.extra_fields.get().value, "University A")
        self.assertTrue(
            item.audit_events.filter(
                event_type=AuditEvent.EventType.ROLLED_OVER,
                actor=actor,
            ).exists()
        )

    def test_copies_existing_indicators_to_project_items(self):
        advancement = self.make_plan(ActionPlan.PlanType.ADVANCEMENT)
        source_item = ActionItem.objects.create(
            action_plan=advancement,
            order=1,
            objective="Objectif",
            measure="Mesure",
            progress_rate=25,
        )
        Indicator.objects.create(
            action_item=source_item,
            label="Taux",
            unit="%",
            baseline_value=10,
            achieved_value=25,
            target_value=100,
        )
        actor = self.make_user(
            username="manager-indicators",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.department,
        )

        project = generate_next_year_project_plan(
            plan_year=self.plan_year,
            department=self.department,
            actor=actor,
        )

        indicator = project.items.get().indicators.get()
        self.assertEqual(indicator.label, "Taux")
        self.assertEqual(indicator.baseline_value, 25)

    def test_rejects_generation_outside_actor_department(self):
        actor = self.make_user(
            username="outside",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.other_department,
        )

        with self.assertRaises(PermissionDenied):
            generate_next_year_project_plan(
                plan_year=self.plan_year,
                department=self.department,
                actor=actor,
            )

    def test_rejects_duplicate_project_plan(self):
        self.make_plan(ActionPlan.PlanType.PROJECT)
        actor = self.make_user(
            username="duplicate",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.department,
        )

        with self.assertRaises(ValidationError):
            generate_next_year_project_plan(
                plan_year=self.plan_year,
                department=self.department,
                actor=actor,
            )
