from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.departments.models import Department


class UserModelTests(TestCase):
    def test_user_defaults_to_viewer_role(self):
        user = get_user_model().objects.create_user(
            username="viewer",
            password="password",
        )

        self.assertEqual(user.role, get_user_model().Role.VIEWER)
        self.assertIsNone(user.department)

    def test_user_accepts_valid_role_and_department(self):
        department = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction de la planification et des etudes",
            name_ar="مديرية التخطيط والدراسات",
        )

        user = get_user_model().objects.create_user(
            username="manager",
            password="password",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=department,
        )

        self.assertEqual(user.role, get_user_model().Role.DIRECTION_MANAGER)
        self.assertEqual(user.department, department)

    def test_user_rejects_unknown_role(self):
        user = get_user_model()(username="invalid", role="UNKNOWN")

        with self.assertRaises(ValidationError):
            user.full_clean()

    def test_superuser_counts_as_application_admin(self):
        user = get_user_model().objects.create_superuser(
            username="root",
            email="root@example.com",
            password="password",
        )

        self.assertTrue(user.is_application_admin)

    def test_admin_role_counts_as_application_admin(self):
        user = get_user_model().objects.create_user(
            username="admin-role",
            password="password",
            role=get_user_model().Role.ADMIN,
        )

        self.assertTrue(user.is_application_admin)
