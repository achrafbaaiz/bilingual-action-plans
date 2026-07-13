from django.test import TestCase
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext


class InterfaceTranslationTests(TestCase):
    def test_french_dashboard_navigation_and_labels_are_translated(self):
        response = self.client.get(
            reverse("dashboard:index"),
            HTTP_ACCEPT_LANGUAGE="fr",
        )

        self.assertContains(response, "Plans d'action annuels")
        self.assertContains(response, "Tableau de bord")
        self.assertContains(response, "Directions")

    def test_arabic_dashboard_navigation_and_labels_are_translated(self):
        response = self.client.get(
            reverse("dashboard:index"),
            HTTP_ACCEPT_LANGUAGE="ar",
        )

        self.assertContains(response, "خطط العمل السنوية")
        self.assertContains(response, "لوحة القيادة")
        self.assertContains(response, "المديريات")

    def test_app_menu_labels_are_translated(self):
        with translation.override("fr"):
            self.assertEqual(gettext("Accounts"), "Comptes")
            self.assertEqual(gettext("Reports"), "Rapports")
            self.assertEqual(gettext("AI generation"), "Generation IA")

        with translation.override("ar"):
            self.assertEqual(gettext("Accounts"), "الحسابات")
            self.assertEqual(gettext("Reports"), "التقارير")
            self.assertEqual(gettext("AI generation"), "التوليد بالذكاء الاصطناعي")
