import csv
from datetime import datetime, timezone
from io import StringIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.dashboard.exports import dashboard_summary_csv
from apps.departments.models import Department


class DashboardSummaryExportTests(TestCase):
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
            status=ActionPlan.Status.SUBMITTED,
        )
        cls.planning_plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.planning,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
            status=ActionPlan.Status.VALIDATED,
        )
        cls.general_late_item = ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=1,
            objective="Late general action",
            measure="Measure",
            progress_rate=50,
            deadline=datetime(2026, 6, 30).date(),
        )
        cls.planning_blocked_item = ActionItem.objects.create(
            action_plan=cls.planning_plan,
            order=1,
            objective="Blocked planning action",
            measure="Measure",
            progress_rate=80,
            observations="blocked by supplier",
            deadline=datetime(2026, 8, 1).date(),
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def rows_for(self, actor):
        generated_at = datetime(2026, 7, 14, 12, 0, tzinfo=timezone.utc)
        content = dashboard_summary_csv(
            plan_year=self.plan_year,
            actor=actor,
            generated_at=generated_at,
        )
        return list(csv.DictReader(StringIO(content)))

    def test_admin_export_includes_dashboard_summary_sections(self):
        admin = self.make_user(
            username="export-admin",
            role=get_user_model().Role.ADMIN,
        )

        rows = self.rows_for(admin)

        self.assertIn("summary", {row["section"] for row in rows})
        self.assertIn("department_completion", {row["section"] for row in rows})
        self.assertIn("year_completion", {row["section"] for row in rows})
        self.assertIn("status", {row["section"] for row in rows})
        self.assertIn("late_or_blocked", {row["section"] for row in rows})
        late_rows = [row for row in rows if row["section"] == "late_or_blocked"]
        self.assertEqual(
            {row["objective"] for row in late_rows},
            {"Late general action", "Blocked planning action"},
        )

    def test_contributor_export_is_department_scoped(self):
        contributor = self.make_user(
            username="export-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        rows = self.rows_for(contributor)

        late_rows = [row for row in rows if row["section"] == "late_or_blocked"]
        self.assertEqual(
            [row["objective"] for row in late_rows],
            ["Late general action"],
        )
        department_rows = [
            row for row in rows if row["section"] == "department_completion"
        ]
        self.assertEqual([row["department"] for row in department_rows], ["GENERAL"])

    def test_export_view_returns_csv_attachment(self):
        admin = self.make_user(
            username="export-view-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.get(
            reverse("dashboard:summary-export"),
            {"plan_year": self.plan_year.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="dashboard-summary-2026.csv"',
        )
        rows = list(csv.DictReader(StringIO(response.content.decode())))
        self.assertTrue(rows)

    def test_export_view_requires_login(self):
        response = self.client.get(
            reverse("dashboard:summary-export"),
            {"plan_year": self.plan_year.pk},
        )

        self.assertEqual(response.status_code, 302)
