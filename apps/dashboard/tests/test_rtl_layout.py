from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation


BASE_DIR = Path(__file__).resolve().parents[3]


class RtlLayoutTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="layout-user",
            password="password",
        )
        self.client.force_login(self.user)

    def test_french_layout_uses_ltr_document_direction(self):
        with translation.override("fr"):
            response = self.client.get(reverse("dashboard:index"))

        self.assertContains(response, 'lang="fr"')
        self.assertContains(response, 'dir="ltr"')
        self.assertContains(response, 'dashboard/css/app.css')

    @override_settings(LANGUAGE_CODE="ar")
    def test_arabic_layout_uses_rtl_document_direction(self):
        with translation.override("ar"):
            response = self.client.get(reverse("dashboard:index"))

        self.assertContains(response, 'lang="ar"')
        self.assertContains(response, 'dir="rtl"')
        self.assertContains(response, 'dashboard/css/app.css')

    def test_rtl_styles_target_core_controls(self):
        stylesheet = (
            BASE_DIR / "apps/dashboard/static/dashboard/css/app.css"
        ).read_text()

        self.assertIn('[dir="rtl"] select', stylesheet)
        self.assertIn('[dir="rtl"] table', stylesheet)
