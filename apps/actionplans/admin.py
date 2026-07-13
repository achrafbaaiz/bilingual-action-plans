from django.contrib import admin

from .models import ActionPlan, PlanYear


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


@admin.register(ActionPlan)
class ActionPlanAdmin(admin.ModelAdmin):
    list_display = (
        "plan_year",
        "department",
        "plan_type",
        "status",
        "submitted_by",
        "submitted_at",
        "validated_by",
        "validated_at",
    )
    list_filter = ("plan_type", "status", "department", "plan_year")
    search_fields = (
        "department__code",
        "department__name_fr",
        "department__name_ar",
    )
    readonly_fields = (
        "submitted_at",
        "validated_at",
        "created_at",
        "updated_at",
    )
    ordering = ("-plan_year__current_year", "department__code", "plan_type")
