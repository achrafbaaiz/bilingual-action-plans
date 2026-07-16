from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext


class InterfaceTranslationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="interface-user",
            password="password",
        )
        self.client.force_login(self.user)

    def test_french_dashboard_navigation_and_labels_are_translated(self):
        response = self.client.get(
            reverse("dashboard:index"),
            HTTP_ACCEPT_LANGUAGE="fr",
        )

        self.assertContains(response, "Suivi institutionnel")
        self.assertContains(response, "Tableau de bord")
        self.assertContains(response, "Actions")

    def test_arabic_dashboard_navigation_and_labels_are_translated(self):
        response = self.client.get(
            reverse("dashboard:index"),
            HTTP_ACCEPT_LANGUAGE="ar",
        )

        self.assertContains(response, "التتبع المؤسساتي")
        self.assertContains(response, "لوحة القيادة")
        self.assertContains(response, "الإجراءات")

    def test_app_menu_labels_are_translated(self):
        with translation.override("fr"):
            self.assertEqual(gettext("Accounts"), "Comptes")
            self.assertEqual(gettext("Reports"), "Rapports")
            self.assertEqual(gettext("AI generation"), "Generation IA")

        with translation.override("ar"):
            self.assertEqual(gettext("Accounts"), "الحسابات")
            self.assertEqual(gettext("Reports"), "التقارير")
            self.assertEqual(gettext("AI generation"), "التوليد بالذكاء الاصطناعي")

    def test_sidebar_uses_logo_and_marks_dashboard_active(self):
        response = self.client.get(reverse("dashboard:index"))

        self.assertContains(response, 'src="/static/images/inau_logo.png"')
        self.assertContains(response, "data-sidebar-toggle")
        self.assertContains(response, "dashboard/js/app.js")
        self.assertContains(
            response,
            'href="/" class="is-active" aria-current="page"',
        )

    def test_login_uses_institution_logo(self):
        self.client.logout()

        response = self.client.get(reverse("accounts:login"))

        self.assertContains(response, 'src="/static/images/inau_logo.png"')

    def test_sidebar_marks_nested_action_sections_active(self):
        actions = self.client.get(reverse("actionplans:action-list"))
        approvals = self.client.get(reverse("actionplans:approval-queue"))
        audit = self.client.get(reverse("actionplans:audit-log"))

        self.assertContains(
            actions,
            'href="/actions/" class="is-active" aria-current="page"',
        )
        self.assertContains(
            approvals,
            'href="/actions/approvals/" class="is-active" aria-current="page"',
        )
        self.assertContains(
            audit,
            'href="/actions/audit/" class="is-active" aria-current="page"',
        )
