from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department


class ReportIndexTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.STUDIES,
            name_fr="Direction des Etudes",
            name_ar="مديرية الدراسات",
        )
        cls.year_2026 = PlanYear.objects.create(current_year=2026, active=False)
        cls.year_2027 = PlanYear.objects.create(current_year=2027, active=True)
        plan = ActionPlan.objects.create(
            plan_year=cls.year_2026,
            department=cls.department,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        ActionItem.objects.create(
            action_plan=plan,
            order=1,
            objective="Rapport inscriptions",
            measure="Consolider les inscriptions",
            progress_rate=75,
            budget_amount=12000,
        )
        cls.user = get_user_model().objects.create_user(
            username="report-index-user",
            password="password",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=cls.department,
        )

    def test_report_index_requires_login(self):
        response = self.client.get(reverse("reports:index"))

        self.assertEqual(response.status_code, 302)

    def test_report_tab_opens_workspace_instead_of_print_view(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("reports:index"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "reports/index.html")
        self.assertContains(
            response,
            'href="/reports/" class="is-active" aria-current="page"',
        )
        self.assertContains(response, 'src="/static/images/inau_logo.png"')

    def test_selected_cycle_is_used_in_all_report_links(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("reports:index"),
            {"plan_year": self.year_2026.pk},
        )

        self.assertContains(response, "Rapport inscriptions", count=0)
        self.assertContains(response, ">75%<")
        self.assertContains(
            response,
            f"plan_year={self.year_2026.pk}&amp;mode=fr",
        )
        self.assertContains(
            response,
            f"action-plans.xlsx?plan_year={self.year_2026.pk}",
        )
