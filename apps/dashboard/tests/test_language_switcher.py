from django.conf import settings
from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse


class LanguageSwitcherTests(TestCase):
    def test_switches_to_arabic_with_safe_next_url(self):
        response = self.client.post(
            reverse("set_language"),
            {
                "language": "ar",
                "next": "/admin/",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/admin/")
        self.assertEqual(
            response.cookies[settings.LANGUAGE_COOKIE_NAME].value,
            "ar",
        )

    def test_switches_to_french_with_safe_next_url(self):
        response = self.client.post(
            reverse("set_language"),
            {
                "language": "fr",
                "next": "/admin/",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/admin/")
        self.assertEqual(
            response.cookies[settings.LANGUAGE_COOKIE_NAME].value,
            "fr",
        )

    def test_rejects_unsafe_next_url(self):
        response = self.client.post(
            reverse("set_language"),
            {
                "language": "ar",
                "next": "https://example.com/phishing",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertNotEqual(response["Location"], "https://example.com/phishing")

    def test_language_cookie_persists_on_next_request(self):
        user = get_user_model().objects.create_user(
            username="language-user",
            password="password",
        )
        self.client.force_login(user)
        response = self.client.post(
            reverse("set_language"),
            {
                "language": "ar",
                "next": "/",
            },
        )
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = response.cookies[
            settings.LANGUAGE_COOKIE_NAME
        ].value

        follow_up = self.client.get(reverse("dashboard:index"))

        self.assertContains(follow_up, 'lang="ar"')
        self.assertContains(follow_up, 'dir="rtl"')


class LanguageSwitcherTemplateTests(SimpleTestCase):
    def test_language_switcher_renders_post_form(self):
        rendered = render_to_string(
            "includes/language_switcher.html",
            {
                "request": type(
                    "Request",
                    (),
                    {"get_full_path": "/admin/"},
                )(),
            },
        )

        self.assertIn('method="post"', rendered)
        self.assertIn('name="language"', rendered)
        self.assertIn('value="fr"', rendered)
        self.assertIn('value="ar"', rendered)
