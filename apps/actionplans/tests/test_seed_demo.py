from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from apps.actionplans.models import ActionItem, ApprovalRequest, Indicator, PlanYear
from apps.departments.models import Department


class SeedDemoCommandTests(TestCase):
    def test_seed_demo_creates_a_complete_idempotent_workspace(self):
        call_command("seed_demo", password="test-password", verbosity=0)
        call_command("seed_demo", password="test-password", verbosity=0)

        self.assertEqual(
            Department.objects.filter(
                active=True,
                code__in=Department.INSTITUTIONAL_CODES,
            ).count(),
            4,
        )
        self.assertEqual(
            get_user_model().objects.filter(username__endswith="_demo").count(),
            5,
        )
        self.assertEqual(
            get_user_model().objects.filter(
                username__in=(
                    "etudes_demo",
                    "recherche_demo",
                    "formation_demo",
                    "secretariat_demo",
                ),
                role=get_user_model().Role.DIRECTION_MANAGER,
            ).count(),
            4,
        )
        self.assertEqual(ActionItem.objects.count(), 8)
        self.assertEqual(Indicator.objects.count(), 8)
        self.assertEqual(PlanYear.objects.filter(active=True).count(), 1)
        self.assertEqual(
            ApprovalRequest.objects.filter(
                status=ApprovalRequest.Status.PENDING,
            ).count(),
            1,
        )
