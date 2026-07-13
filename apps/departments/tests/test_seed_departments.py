from django.core.management import call_command
from django.test import TestCase

from apps.departments.models import Department


class SeedDepartmentsTests(TestCase):
    def test_seed_departments_is_idempotent(self):
        call_command("seed_departments", verbosity=0)
        call_command("seed_departments", verbosity=0)

        self.assertEqual(Department.objects.count(), 5)
        self.assertEqual(
            set(Department.objects.values_list("code", flat=True)),
            set(Department.Code.values),
        )
        self.assertEqual(Department.objects.filter(active=True).count(), 5)

    def test_seed_updates_existing_department(self):
        Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Ancien nom",
            name_ar="اسم قديم",
            active=False,
        )

        call_command("seed_departments", verbosity=0)

        department = Department.objects.get(code=Department.Code.GENERAL)
        self.assertEqual(department.name_fr, "Direction generale")
        self.assertTrue(department.active)
