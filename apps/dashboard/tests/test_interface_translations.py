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
from django.contrib.auth import get_user_model
