from django.apps import apps
from django.test import SimpleTestCase


class AiGenerationAppTests(SimpleTestCase):
    def test_app_is_registered(self):
        self.assertEqual(
            apps.get_app_config("ai_generation").name,
            "apps.ai_generation",
        )
