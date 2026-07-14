from django.contrib import admin
from django import forms
from django.utils.translation import gettext_lazy as _

from .models import ActionItem, ActionPlan, Indicator, PlanYear


class ActionItemAdminForm(forms.ModelForm):
    planning_year = forms.IntegerField(
        label=_("planning year"),
        min_value=2000,
        max_value=2100,
        required=False,
        help_text=_("Type the reference year, for example 2026."),
    )
    department = forms.ModelChoiceField(
        label=_("department"),
        queryset=None,
        required=False,
    )
    plan_type = forms.ChoiceField(
        label=_("plan type"),
        choices=ActionPlan.PlanType.choices,
        required=False,
    )

    class Meta:
        model = ActionItem
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.departments.models import Department

        self.fields["action_plan"].required = False
        self.fields["department"].queryset = Department.objects.filter(
            active=True,
        ).order_by("code")
        if self.instance and self.instance.action_plan_id:
            plan = self.instance.action_plan
            self.fields["planning_year"].initial = plan.plan_year.current_year
            self.fields["department"].initial = plan.department_id
            self.fields["plan_type"].initial = plan.plan_type

    def clean(self):
        cleaned_data = super().clean()
        action_plan = cleaned_data.get("action_plan")
        planning_year = cleaned_data.get("planning_year")
        department = cleaned_data.get("department")
        plan_type = cleaned_data.get("plan_type")
        if action_plan is None and not all([planning_year, department, plan_type]):
            raise forms.ValidationError(
                _(
                    "Select an existing action plan or enter a year, department, "
                    "and plan type to create one automatically.",
                )
            )
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        if instance.action_plan_id is None:
            plan_year, _created = PlanYear.objects.get_or_create(
                current_year=self.cleaned_data["planning_year"],
            )
            action_plan, _created = ActionPlan.objects.get_or_create(
                plan_year=plan_year,
                department=self.cleaned_data["department"],
                plan_type=self.cleaned_data["plan_type"],
            )
            instance.action_plan = action_plan
        if commit:
            instance.save()
            self.save_m2m()
        return instance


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
    form = ActionItemAdminForm
    autocomplete_fields = ("action_plan",)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "action_plan",
                    "planning_year",
                    "department",
                    "plan_type",
                    "order",
                    "objective",
                    "measure",
                    "forecast",
                    "realization",
                    "progress_rate",
                    "observations",
                    "description",
                    "deadline",
                    "source_row_number",
                ),
            },
        ),
    )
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
