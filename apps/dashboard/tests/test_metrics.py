from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.dashboard.metrics import (
    actions_by_status,
    completion_by_department,
    completion_by_year,
    late_or_blocked_actions,
)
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


class ActionsByStatusTests(TestCase):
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
        cls.submitted = cls.make_plan(
            cls.general,
            ActionPlan.Status.SUBMITTED,
            ActionPlan.PlanType.ADVANCEMENT,
        )
        cls.validated = cls.make_plan(
            cls.general,
            ActionPlan.Status.VALIDATED,
            ActionPlan.PlanType.PROJECT,
        )
        cls.other_submitted = cls.make_plan(
            cls.planning,
            ActionPlan.Status.SUBMITTED,
            ActionPlan.PlanType.ADVANCEMENT,
        )
        for index, plan in enumerate(
            [cls.submitted, cls.validated, cls.other_submitted],
            start=1,
        ):
            ActionItem.objects.create(
                action_plan=plan,
                order=1,
                objective=f"Objective {index}",
                measure=f"Measure {index}",
                progress_rate=25,
            )

    @classmethod
    def make_plan(cls, department, status, plan_type):
        return ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=department,
            plan_type=plan_type,
            status=status,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def metric_by_status(self, metrics, status):
        return next(metric for metric in metrics if metric.status == status)

    def test_admin_sees_plan_and_action_counts_by_status(self):
        admin = self.make_user(
            username="status-admin",
            role=get_user_model().Role.ADMIN,
        )

        metrics = actions_by_status(plan_year=self.plan_year, actor=admin)

        submitted = self.metric_by_status(metrics, ActionPlan.Status.SUBMITTED)
        validated = self.metric_by_status(metrics, ActionPlan.Status.VALIDATED)
        self.assertEqual(submitted.plan_count, 2)
        self.assertEqual(submitted.action_count, 2)
        self.assertEqual(validated.plan_count, 1)
        self.assertEqual(validated.action_count, 1)

    def test_contributor_status_counts_are_department_scoped(self):
        contributor = self.make_user(
            username="status-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        metrics = actions_by_status(plan_year=self.plan_year, actor=contributor)

        submitted = self.metric_by_status(metrics, ActionPlan.Status.SUBMITTED)
        self.assertEqual(submitted.plan_count, 1)
        self.assertEqual(submitted.action_count, 1)


class LateOrBlockedActionsTests(TestCase):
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
        cls.general_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.general,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        cls.planning_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.planning,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        cls.archived_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.general,
            plan_type=ActionPlan.PlanType.PROJECT,
            status=ActionPlan.Status.ARCHIVED,
        )
        cls.late_item = ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=1,
            objective="Late",
            measure="Late",
            progress_rate=50,
            deadline=timezone.datetime(2026, 6, 30).date(),
        )
        cls.blocked_item = ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=2,
            objective="Blocked",
            measure="Blocked",
            progress_rate=100,
            observations="Execution blocked by dependency.",
            deadline=timezone.datetime(2026, 8, 1).date(),
        )
        cls.other_department_item = ActionItem.objects.create(
            action_plan=cls.planning_plan,
            order=1,
            objective="Planning late",
            measure="Planning late",
            progress_rate=10,
            deadline=timezone.datetime(2026, 6, 15).date(),
        )
        cls.complete_past_item = ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=3,
            objective="Done",
            measure="Done",
            progress_rate=100,
            deadline=timezone.datetime(2026, 6, 1).date(),
        )
        cls.archived_late_item = ActionItem.objects.create(
            action_plan=cls.archived_plan,
            order=1,
            objective="Archived late",
            measure="Archived late",
            progress_rate=0,
            deadline=timezone.datetime(2026, 6, 1).date(),
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_admin_sees_late_or_blocked_actions(self):
        admin = self.make_user(
            username="late-admin",
            role=get_user_model().Role.ADMIN,
        )

        metrics = late_or_blocked_actions(
            plan_year=self.plan_year,
            actor=admin,
            as_of=timezone.datetime(2026, 7, 14).date(),
        )

        self.assertEqual(
            [metric.action_item for metric in metrics],
            [self.late_item, self.blocked_item, self.other_department_item],
        )
        self.assertEqual([metric.reason for metric in metrics], ["late", "blocked", "late"])

    def test_contributor_only_sees_department_late_or_blocked_actions(self):
        contributor = self.make_user(
            username="late-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        metrics = late_or_blocked_actions(
            plan_year=self.plan_year,
            actor=contributor,
            as_of=timezone.datetime(2026, 7, 14).date(),
        )

        self.assertEqual(
            [metric.action_item for metric in metrics],
            [self.late_item, self.blocked_item],
        )

    def test_arabic_blocker_observation_is_flagged(self):
        admin = self.make_user(
            username="arabic-late-admin",
            role=get_user_model().Role.ADMIN,
        )
        blocked_item = ActionItem.objects.create(
            action_plan=self.general_plan,
            order=4,
            objective="Arabic blocker",
            measure="Arabic blocker",
            progress_rate=25,
            observations="النشاط متعثر بسبب الاعتماد الخارجي.",
            deadline=timezone.datetime(2026, 8, 1).date(),
        )

        metrics = late_or_blocked_actions(
            plan_year=self.plan_year,
            actor=admin,
            as_of=timezone.datetime(2026, 7, 14).date(),
        )

        self.assertIn(blocked_item, [metric.action_item for metric in metrics])
