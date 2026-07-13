from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import translation

from apps.departments.models import Department


class DepartmentModelTests(TestCase):
    def test_rejects_unknown_code(self):
        department = Department(
            code="UNKNOWN",
            name_fr="Direction inconnue",
            name_ar="مديرية غير معروفة",
        )

        with self.assertRaises(ValidationError):
            department.full_clean()

    def test_localized_name_uses_active_language(self):
        department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )

        with translation.override("fr"):
            self.assertEqual(department.localized_name, "Direction generale")

        with translation.override("ar"):
            self.assertEqual(department.localized_name, "المديرية العامة")

    @override_settings(LANGUAGE_CODE="fr")
    def test_string_uses_localized_name(self):
        department = Department.objects.create(
            code=Department.Code.HR,
            name_fr="Direction des ressources humaines",
            name_ar="مديرية الموارد البشرية",
        )

        with translation.override("fr"):
            self.assertEqual(str(department), "Direction des ressources humaines")
