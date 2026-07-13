from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from apps.actionplans.models import PlanYear


class PlanYearModelTests(TestCase):
    def test_exposes_adjacent_years(self):
        plan_year = PlanYear.objects.create(current_year=2026)

        self.assertEqual(plan_year.previous_year, 2025)
        self.assertEqual(plan_year.next_year, 2027)
        self.assertEqual(str(plan_year), "2026")

    def test_rejects_year_outside_supported_range(self):
        plan_year = PlanYear(current_year=1999)

        with self.assertRaises(ValidationError):
            plan_year.full_clean()

    def test_rejects_active_closed_cycle(self):
        plan_year = PlanYear(current_year=2026, active=True, closed=True)

        with self.assertRaises(ValidationError):
            plan_year.full_clean()

    def test_rejects_duplicate_current_year(self):
        PlanYear.objects.create(current_year=2026)

        with self.assertRaises(IntegrityError):
            PlanYear.objects.create(current_year=2026)
