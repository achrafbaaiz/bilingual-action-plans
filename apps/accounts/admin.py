from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "Application access",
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
            "Application access",
            {
                "fields": (
                    "role",
                    "department",
                ),
            },
        ),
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
