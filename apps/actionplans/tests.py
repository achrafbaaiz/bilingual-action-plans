from django.apps import apps
from django.test import SimpleTestCase


class ActionPlansAppTests(SimpleTestCase):
    def test_app_is_registered(self):
        self.assertEqual(
            apps.get_app_config("actionplans").name,
            "apps.actionplans",
        )
