from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.accounts.permissions import Capability, user_has_capability
from apps.accounts.services import (
    require_department_manager_access,
    user_can_manage_department,
    user_can_review_department_plans,
    validate_user_access_update,
)
from apps.departments.models import Department


class DirectionManagerAccessTests(TestCase):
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

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_direction_manager_has_review_capability(self):
        user = self.make_user(
            username="manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        self.assertTrue(user_has_capability(user, Capability.REVIEW_ASSIGNED_PLANS))
        self.assertTrue(user_can_review_department_plans(user, self.general))

    def test_direction_manager_is_restricted_to_assigned_department(self):
        user = self.make_user(
            username="restricted-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        self.assertTrue(user_can_manage_department(user, self.general))
        self.assertFalse(user_can_manage_department(user, self.planning))

    def test_rejects_manager_access_outside_department(self):
        user = self.make_user(
            username="outside-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        with self.assertRaises(PermissionDenied):
            require_department_manager_access(user, self.planning)

    def test_admin_can_manage_any_department(self):
        user = self.make_user(
            username="admin",
            role=get_user_model().Role.ADMIN,
        )

        self.assertTrue(user_can_manage_department(user, self.general))
        self.assertTrue(user_can_manage_department(user, self.planning))

    def test_user_cannot_change_own_role(self):
        user = self.make_user(
            username="self-role",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        with self.assertRaises(ValidationError):
            validate_user_access_update(
                actor=user,
                target=user,
                role=get_user_model().Role.ADMIN,
                department=self.general,
            )

    def test_user_cannot_change_own_department(self):
        user = self.make_user(
            username="self-department",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.general,
        )

        with self.assertRaises(ValidationError):
            validate_user_access_update(
                actor=user,
                target=user,
                role=get_user_model().Role.DIRECTION_MANAGER,
                department=self.planning,
            )
