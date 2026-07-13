from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from apps.accounts.admin import UserAdmin
from apps.accounts.permissions import Capability, user_has_capability
from apps.departments.admin import DepartmentAdmin
from apps.departments.models import Department


class AdminAccessTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user_admin = UserAdmin(get_user_model(), admin.site)
        self.department_admin = DepartmentAdmin(Department, admin.site)

    def request_for(self, user):
        request = self.factory.get("/admin/")
        request.user = user
        return request

    def test_staff_admin_role_can_manage_users_and_departments(self):
        user = get_user_model().objects.create_user(
            username="admin-role",
            password="password",
            role=get_user_model().Role.ADMIN,
            is_staff=True,
        )
        request = self.request_for(user)

        self.assertTrue(user_has_capability(user, Capability.MANAGE_USERS))
        self.assertTrue(self.user_admin.has_view_permission(request))
        self.assertTrue(self.user_admin.has_change_permission(request))
        self.assertTrue(self.department_admin.has_view_permission(request))
        self.assertTrue(self.department_admin.has_change_permission(request))

    def test_admin_role_without_staff_cannot_use_admin_site(self):
        user = get_user_model().objects.create_user(
            username="not-staff",
            password="password",
            role=get_user_model().Role.ADMIN,
            is_staff=False,
        )
        request = self.request_for(user)

        self.assertFalse(self.user_admin.has_view_permission(request))
        self.assertFalse(self.department_admin.has_view_permission(request))

    def test_direction_manager_cannot_manage_admin_models(self):
        user = get_user_model().objects.create_user(
            username="manager",
            password="password",
            role=get_user_model().Role.DIRECTION_MANAGER,
            is_staff=True,
        )
        request = self.request_for(user)

        self.assertFalse(self.user_admin.has_view_permission(request))
        self.assertFalse(self.department_admin.has_change_permission(request))

    def test_destructive_admin_actions_require_superuser(self):
        role_admin = get_user_model().objects.create_user(
            username="role-admin",
            password="password",
            role=get_user_model().Role.ADMIN,
            is_staff=True,
        )
        superuser = get_user_model().objects.create_superuser(
            username="root",
            email="root@example.com",
            password="password",
        )

        self.assertFalse(
            self.department_admin.has_delete_permission(self.request_for(role_admin)),
        )
        self.assertFalse(self.user_admin.has_delete_permission(self.request_for(role_admin)))
        self.assertTrue(
            self.department_admin.has_delete_permission(self.request_for(superuser)),
        )
        self.assertTrue(self.user_admin.has_delete_permission(self.request_for(superuser)))
