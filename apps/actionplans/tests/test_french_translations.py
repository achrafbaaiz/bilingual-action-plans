from django.test import SimpleTestCase
from django.utils import translation
from django.utils.translation import gettext


class FrenchTranslationTests(SimpleTestCase):
    def test_core_domain_terms_are_translated(self):
        with translation.override("fr"):
            self.assertEqual(gettext("action plans"), "plans d'action")
            self.assertEqual(gettext("Direction manager"), "Responsable de direction")
            self.assertEqual(gettext("Submitted"), "Soumis")

    def test_validation_message_is_translated(self):
        with translation.override("fr"):
            self.assertEqual(
                gettext("Add at least one action item before submission."),
                "Ajoutez au moins une action avant la soumission.",
            )
