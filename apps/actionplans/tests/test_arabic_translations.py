from django.test import SimpleTestCase
from django.utils import translation
from django.utils.translation import gettext


class ArabicTranslationTests(SimpleTestCase):
    def test_core_domain_terms_are_translated(self):
        with translation.override("ar"):
            self.assertEqual(gettext("action plans"), "خطط العمل")
            self.assertEqual(gettext("Direction manager"), "مسؤول المديرية")
            self.assertEqual(gettext("Submitted"), "مقدم")

    def test_validation_message_is_translated(self):
        with translation.override("ar"):
            self.assertEqual(
                gettext("Add at least one action item before submission."),
                "أضف إجراء واحدا على الأقل قبل التقديم.",
            )
