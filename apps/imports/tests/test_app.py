from django.apps import apps
from django.test import SimpleTestCase


class ImportsAppTests(SimpleTestCase):
    def test_app_is_registered(self):
        self.assertEqual(apps.get_app_config("imports").name, "apps.imports")
