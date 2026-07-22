from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department


class ReportPermissionMatrixTests(TestCase):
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
        cls.general_item = ActionItem.objects.create(
            action_plan=cls.general_plan,
            order=1,
            objective="General restricted objective",
            measure="General measure",
            progress_rate=50,
        )
        cls.planning_item = ActionItem.objects.create(
            action_plan=cls.planning_plan,
            order=1,
            objective="Planning restricted objective",
            measure="Planning measure",
            progress_rate=80,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_anonymous_users_cannot_download_or_print_reports(self):
        for url_name in [
            "reports:index",
            "reports:action-plans-excel",
            "reports:action-plans-pdf",
            "reports:action-plans-bilingual",
            "reports:action-plans-print",
        ]:
            response = self.client.get(
                reverse(url_name),
                {"plan_year": self.plan_year.pk},
            )

            self.assertEqual(response.status_code, 302)

    def test_viewer_and_contributor_see_only_assigned_department(self):
        roles = [
            get_user_model().Role.VIEWER,
            get_user_model().Role.CONTRIBUTOR,
        ]
        for role in roles:
            user = self.make_user(
                username=f"report-{role.lower()}",
                role=role,
                department=self.general,
            )
            self.client.force_login(user)

            response = self.client.get(
                reverse("reports:action-plans-print"),
                {"plan_year": self.plan_year.pk},
            )

            self.assertContains(response, "General restricted objective")
            self.assertNotContains(response, "Planning restricted objective")
            self.client.logout()

    def test_direction_manager_sees_institution_wide_reports(self):
        manager = self.make_user(
            username="report-direction-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )
        self.client.force_login(manager)

        response = self.client.get(
            reverse("reports:action-plans-print"),
            {"plan_year": self.plan_year.pk},
        )

        self.assertContains(response, "General restricted objective")
        self.assertContains(response, "Planning restricted objective")

    def test_admin_and_superuser_see_cross_department_reports(self):
        users = [
            self.make_user(
                username="report-admin",
                role=get_user_model().Role.ADMIN,
            ),
            get_user_model().objects.create_superuser(
                username="report-root",
                email="root@example.com",
                password="password",
            ),
        ]
        for user in users:
            self.client.force_login(user)

            response = self.client.get(
                reverse("reports:action-plans-print"),
                {"plan_year": self.plan_year.pk},
            )

            self.assertContains(response, "General restricted objective")
            self.assertContains(response, "Planning restricted objective")
            self.client.logout()

    def test_direct_department_filter_cannot_leak_other_department(self):
        contributor = self.make_user(
            username="report-cross-filter",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )
        self.client.force_login(contributor)

        response = self.client.get(
            reverse("reports:action-plans-print"),
            {"plan_year": self.plan_year.pk, "department": self.planning.pk},
        )

        self.assertNotContains(response, "Planning restricted objective")
        self.assertNotContains(response, "General restricted objective")

    def test_excel_export_is_scoped_for_restricted_user(self):
        contributor = self.make_user(
            username="report-excel-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )
        self.client.force_login(contributor)

        response = self.client.get(
            reverse("reports:action-plans-bilingual"),
            {"plan_year": self.plan_year.pk},
        )

        content = response.content.decode()
        self.assertIn("General restricted objective", content)
        self.assertNotIn("Planning restricted objective", content)

    def test_report_index_does_not_embed_action_data(self):
        contributor = self.make_user(
            username="report-index-contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )
        self.client.force_login(contributor)

        response = self.client.get(reverse("reports:index"))

        self.assertNotContains(response, "General restricted objective")
        self.assertNotContains(response, "Planning restricted objective")
        self.assertContains(response, 'name="document"')

    def test_direction_manager_can_print_each_institutional_period(self):
        manager = self.make_user(
            username="report-period-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )
        self.client.force_login(manager)

        for plan_type in ActionPlan.PlanType.values:
            response = self.client.get(
                reverse("reports:action-plans-print"),
                {
                    "plan_year": self.plan_year.pk,
                    "plan_type": plan_type,
                },
            )
            self.assertEqual(response.status_code, 200)

    def test_direction_manager_can_export_a_visible_department_period(self):
        manager = self.make_user(
            username="report-department-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )
        self.client.force_login(manager)

        response = self.client.get(
            reverse("reports:action-plans-excel"),
            {
                "plan_year": self.plan_year.pk,
                "plan_type": ActionPlan.PlanType.ADVANCEMENT,
                "department": self.planning.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
