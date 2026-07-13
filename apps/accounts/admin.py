from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.utils.translation import gettext_lazy as _

from .permissions import Capability, user_has_capability
from .models import User


def _has_admin_access(user) -> bool:
    return bool(
        getattr(user, "is_active", False)
        and getattr(user, "is_staff", False)
        and user_has_capability(user, Capability.MANAGE_USERS)
    )


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            _("Application access"),
            {
                "fields": (
                    "role",
                    "department",
                ),
            },
        ),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        (
            _("Application access"),
            {
                "fields": (
                    "role",
                    "department",
                ),
            },
        ),
    )
    readonly_fields = (
        "last_login",
        "date_joined",
    )
    list_display = (
        "username",
        "email",
        "role",
        "department",
        "is_staff",
        "is_superuser",
        "is_active",
    )
    list_filter = DjangoUserAdmin.list_filter + (
        "role",
        "department",
    )
    search_fields = (
        "username",
        "email",
        "first_name",
        "last_name",
        "department__name_fr",
        "department__name_ar",
    )

    def has_module_permission(self, request):
        return _has_admin_access(request.user)

    def has_view_permission(self, request, obj=None):
        return _has_admin_access(request.user)

    def has_add_permission(self, request):
        return _has_admin_access(request.user)

    def has_change_permission(self, request, obj=None):
        return _has_admin_access(request.user)

    def has_delete_permission(self, request, obj=None):
        return bool(request.user.is_active and request.user.is_superuser)
