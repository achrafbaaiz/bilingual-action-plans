from django.contrib import admin

from .models import PlanYear


@admin.register(PlanYear)
class PlanYearAdmin(admin.ModelAdmin):
    list_display = (
        "current_year",
        "previous_year",
        "next_year",
        "active",
        "closed",
        "updated_at",
    )
    list_filter = ("active", "closed")
    search_fields = ("current_year",)
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-current_year",)
