from django.contrib import admin

from .models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name_fr", "name_ar", "active")
    list_filter = ("active",)
    search_fields = ("code", "name_fr", "name_ar")
    ordering = ("code",)
