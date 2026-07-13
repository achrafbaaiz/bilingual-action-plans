from django.contrib import admin

from apps.accounts.permissions import Capability, user_has_capability

from .models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name_fr", "name_ar", "active")
    list_filter = ("active",)
    search_fields = ("code", "name_fr", "name_ar")
    ordering = ("code",)

    def _has_department_admin_access(self, request) -> bool:
        return bool(
            getattr(request.user, "is_active", False)
            and getattr(request.user, "is_staff", False)
            and user_has_capability(request.user, Capability.MANAGE_ALL_DEPARTMENTS)
        )

    def has_module_permission(self, request):
        return self._has_department_admin_access(request)

    def has_view_permission(self, request, obj=None):
        return self._has_department_admin_access(request)

    def has_add_permission(self, request):
        return self._has_department_admin_access(request)

    def has_change_permission(self, request, obj=None):
        return self._has_department_admin_access(request)

    def has_delete_permission(self, request, obj=None):
        return bool(request.user.is_active and request.user.is_superuser)
