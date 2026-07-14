from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.dashboard.metrics import completion_by_department, completion_by_year
from apps.departments.models import Department


class CompletionByDepartmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.general = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.planning = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction planification",
            name_ar="مديرية التخطيط",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        general_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.general,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        planning_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.planning,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        ActionItem.objects.create(
            action_plan=general_plan,
            order=1,
            objective="A",
            measure="A",
            progress_rate=50,
        )
        ActionItem.objects.create(
            action_plan=general_plan,
            order=2,
            objective="B",
            measure="B",
            progress_rate=100,
        )
        ActionItem.objects.create(
            action_plan=planning_plan,
            order=1,
            objective="C",
            measure="C",
            progress_rate=25,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_admin_sees_completion_for_all_departments(self):
        admin = self.make_user(username="admin", role=get_user_model().Role.ADMIN)

        metrics = completion_by_department(plan_year=self.plan_year, actor=admin)

        self.assertEqual(len(metrics), 2)
        self.assertEqual(metrics[0].department, self.general)
        self.assertEqual(metrics[0].action_count, 2)
        self.assertEqual(metrics[0].average_completion, Decimal("75"))
        self.assertEqual(metrics[1].department, self.planning)
        self.assertEqual(metrics[1].average_completion, Decimal("25"))

    def test_contributor_sees_only_assigned_department_completion(self):
        contributor = self.make_user(
            username="contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        metrics = completion_by_department(
            plan_year=self.plan_year,
            actor=contributor,
        )

        self.assertEqual(len(metrics), 1)
        self.assertEqual(metrics[0].department, self.general)


class CompletionByYearTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.general = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.planning = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction planification",
            name_ar="مديرية التخطيط",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        for plan_type, progress in [
            (ActionPlan.PlanType.BILAN, 100),
            (ActionPlan.PlanType.ADVANCEMENT, 50),
            (ActionPlan.PlanType.PROJECT, 0),
        ]:
            plan = ActionPlan.objects.create(
                plan_year=cls.plan_year,
                department=cls.general,
                plan_type=plan_type,
            )
            ActionItem.objects.create(
                action_plan=plan,
                order=1,
                objective=f"{plan_type} objective",
                measure=f"{plan_type} measure",
                progress_rate=progress,
            )
        planning_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.planning,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        ActionItem.objects.create(
            action_plan=planning_plan,
            order=1,
            objective="Planning",
            measure="Planning",
            progress_rate=25,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_admin_sees_completion_for_cycle_years(self):
        admin = self.make_user(username="year-admin", role=get_user_model().Role.ADMIN)

        metrics = completion_by_year(plan_year=self.plan_year, actor=admin)

        self.assertEqual([metric.calendar_year for metric in metrics], [2025, 2026, 2027])
        self.assertEqual(metrics[0].average_completion, Decimal("100"))
        self.assertEqual(metrics[1].action_count, 2)
        self.assertEqual(metrics[1].average_completion, Decimal("37.5"))
        self.assertEqual(metrics[2].average_completion, Decimal("0"))

    def test_department_filter_limits_year_completion(self):
        admin = self.make_user(
            username="year-filter-admin",
            role=get_user_model().Role.ADMIN,
        )

        metrics = completion_by_year(
            plan_year=self.plan_year,
            actor=admin,
            department=self.general,
        )

        self.assertEqual(metrics[1].action_count, 1)
        self.assertEqual(metrics[1].average_completion, Decimal("50"))
