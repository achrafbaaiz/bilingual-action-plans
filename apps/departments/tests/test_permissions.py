from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase

from apps.departments.models import Department
from apps.departments.permissions import (
    has_cross_department_access,
    require_department_access,
    scope_queryset_to_user,
    user_can_access_department,
)


class DepartmentPermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.general = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.planning = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction de la planification et des etudes",
            name_ar="مديرية التخطيط والدراسات",
        )
        cls.inactive = Department.objects.create(
            code=Department.Code.IT,
            name_fr="Direction des systemes d'information",
            name_ar="مديرية نظم المعلومات",
            active=False,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username", "user"),
            password="password",
            **kwargs,
        )

    def test_admin_role_has_cross_department_access(self):
        user = self.make_user(
            username="admin",
            role=get_user_model().Role.ADMIN,
        )

        self.assertTrue(has_cross_department_access(user))
        self.assertEqual(scope_queryset_to_user(Department.objects.all(), user).count(), 3)

    def test_superuser_has_cross_department_access(self):
        user = get_user_model().objects.create_superuser(
            username="root",
            email="root@example.com",
            password="password",
        )

        self.assertTrue(has_cross_department_access(user))

    def test_department_user_only_sees_assigned_active_department(self):
        user = self.make_user(
            username="manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        queryset = scope_queryset_to_user(Department.objects.all(), user, department_field="id")

        self.assertEqual(list(queryset), [self.general])
        self.assertTrue(user_can_access_department(user, self.general))
        self.assertFalse(user_can_access_department(user, self.planning))

    def test_unassigned_user_gets_empty_queryset(self):
        user = self.make_user(username="unassigned")

        queryset = scope_queryset_to_user(Department.objects.all(), user)

        self.assertFalse(queryset.exists())

    def test_inactive_department_assignment_gets_empty_queryset(self):
        user = self.make_user(
            username="inactive",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.inactive,
        )

        queryset = scope_queryset_to_user(Department.objects.all(), user)

        self.assertFalse(queryset.exists())

    def test_rejects_department_outside_scope(self):
        user = self.make_user(
            username="contributor",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.general,
        )

        with self.assertRaises(PermissionDenied):
            require_department_access(user, self.planning)
