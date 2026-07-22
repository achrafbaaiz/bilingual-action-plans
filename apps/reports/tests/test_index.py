from datetime import date
from unittest.mock import patch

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
        cls.item = ActionItem.objects.create(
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

    def test_report_workspace_has_one_document_selector(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("reports:index"))

        self.assertContains(response, 'class="report-launcher"')
        self.assertContains(response, 'name="document"', count=1)
        self.assertContains(
            response,
            'class="button button--primary" type="submit"',
            count=1,
        )
        self.assertContains(response, reverse("reports:action-plans-print"))
        self.assertNotContains(response, 'name="department"')
        self.assertNotContains(response, 'name="mode"')

    def test_selector_lists_every_period_and_defaults_to_the_active_year(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("reports:index"))

        groups = response.context["document_groups"]
        self.assertEqual([group["plan_year"] for group in groups], [
            self.year_2027,
            self.year_2026,
        ])
        self.assertEqual(sum(len(group["documents"]) for group in groups), 6)
        selected = [
            document
            for group in groups
            for document in group["documents"]
            if document["selected"]
        ]
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["value"], ActionPlan.PlanType.ADVANCEMENT)
        self.assertEqual(selected[0]["year"], 2027)
        self.assertContains(
            response,
            f'value="{self.year_2027.pk}:ADVANCEMENT" selected',
        )

    def test_selector_prefers_the_active_current_cycle_over_a_future_cycle(self):
        self.year_2026.active = True
        self.year_2026.save(update_fields=["active"])
        PlanYear.objects.create(current_year=2028, active=True)
        self.client.force_login(self.user)

        with patch(
            "apps.reports.views.timezone.localdate",
            return_value=date(2026, 7, 22),
        ):
            response = self.client.get(reverse("reports:index"))

        selected = [
            document
            for group in response.context["document_groups"]
            for document in group["documents"]
            if document["selected"]
        ]
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["key"], f"{self.year_2026.pk}:ADVANCEMENT")

    def test_report_workspace_has_no_action_or_statistics_selector(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("reports:index"))

        self.assertNotContains(response, 'name="action"')
        self.assertNotContains(response, "Rapport inscriptions")
        self.assertNotContains(response, "report-document--bilan")
        self.assertNotContains(response, "report-metric")

    def test_action_detail_does_not_offer_an_individual_report(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("actionplans:action-detail", args=[self.item.pk])
        )

        self.assertNotContains(response, "/reports/actions/")
        self.assertNotContains(response, "Télécharger cette action en Excel")
