from django.contrib import admin

from .models import ActionItem, ActionPlan, Indicator, PlanYear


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
    autocomplete_fields = ("plan_year", "department")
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
        "plan_year__current_year",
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
    inlines = []


class ActionItemInline(admin.TabularInline):
    model = ActionItem
    extra = 0
    fields = (
        "order",
        "objective",
        "measure",
        "forecast",
        "realization",
        "progress_rate",
        "deadline",
    )


ActionPlanAdmin.inlines = [ActionItemInline]


class IndicatorInline(admin.TabularInline):
    model = Indicator
    extra = 0
    fields = (
        "label",
        "value_type",
        "unit",
        "baseline_value",
        "target_value",
        "achieved_value",
        "text_value",
    )


@admin.register(ActionItem)
class ActionItemAdmin(admin.ModelAdmin):
    autocomplete_fields = ("action_plan",)
    list_display = (
        "action_plan",
        "order",
        "objective",
        "progress_rate",
        "deadline",
        "source_row_number",
    )
    list_filter = ("action_plan__plan_type", "action_plan__status")
    search_fields = (
        "objective",
        "measure",
        "forecast",
        "realization",
        "observations",
    )
    ordering = ("action_plan", "order")
    inlines = [IndicatorInline]


@admin.register(Indicator)
class IndicatorAdmin(admin.ModelAdmin):
    list_display = (
        "label",
        "action_item",
        "value_type",
        "unit",
        "baseline_value",
        "target_value",
        "achieved_value",
    )
    list_filter = ("value_type", "unit")
    search_fields = (
        "label",
        "unit",
        "text_value",
        "action_item__objective",
    )
