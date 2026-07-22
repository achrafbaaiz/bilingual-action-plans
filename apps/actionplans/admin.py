from django.contrib import admin
from django import forms
from django.utils.translation import gettext_lazy as _

from .audit import action_item_changes, action_item_snapshot, record_audit_event

from .models import (
    ActionItem,
    ActionItemExtraField,
    ActionMeasure,
    ActionPlan,
    ApprovalRequest,
    AuditEvent,
    Indicator,
    Notification,
    PlanYear,
)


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
        self.fields["category"].required = False
        self.fields["department"].queryset = Department.objects.filter(
            active=True,
        ).order_by("code")
        if self.instance and self.instance.action_plan_id:
            self.audit_before = (
                action_item_snapshot(self.instance) if self.instance.pk else None
            )
            plan = self.instance.action_plan
            self.fields["planning_year"].initial = plan.plan_year.current_year
            self.fields["department"].initial = plan.department_id
            self.fields["plan_type"].initial = plan.plan_type

    def clean_category(self):
        return self.cleaned_data.get("category") or ActionItem.TrackingCategory.OTHER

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
    readonly_fields = (
        "closed",
        "closed_by",
        "closed_at",
        "created_at",
        "updated_at",
    )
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


class ActionItemExtraFieldInline(admin.TabularInline):
    model = ActionItemExtraField
    extra = 0
    fields = ("order", "label", "value")
    ordering = ("order", "id")


class ActionMeasureInline(admin.TabularInline):
    model = ActionMeasure
    extra = 1
    min_num = 1
    fields = ("order", "description", "progress_rate")
    ordering = ("order", "id")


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
                    "category",
                    "objective",
                    "responsible",
                    "forecast",
                    "realization",
                    "progress_rate",
                    "observations",
                    "description",
                    "deadline",
                    "budget_amount",
                    "source_row_number",
                    "carried_from",
                ),
            },
        ),
    )
    list_display = (
        "action_plan",
        "order",
        "category",
        "objective",
        "responsible",
        "progress_rate",
        "measure_average",
        "deadline",
        "source_row_number",
    )
    list_filter = ("category", "action_plan__plan_type", "action_plan__status")
    search_fields = (
        "objective",
        "measure",
        "measures__description",
        "forecast",
        "realization",
        "observations",
    )
    ordering = ("action_plan", "order")
    readonly_fields = ("carried_from",)
    inlines = [ActionMeasureInline, IndicatorInline, ActionItemExtraFieldInline]

    @admin.display(description=_("measure progress"))
    def measure_average(self, obj):
        return obj.effective_measure_progress_rate

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        obj = form.instance
        obj._prefetched_objects_cache = {}
        obj.synchronize_measure_summary()
        obj._prefetched_objects_cache = {}
        record_audit_event(
            actor=request.user,
            event_type=(
                AuditEvent.EventType.UPDATED
                if change
                else AuditEvent.EventType.CREATED
            ),
            description=(
                _("Action %(action)s was updated.")
                if change
                else _("Action %(action)s was created.")
            )
            % {"action": obj},
            item=obj,
            changes=action_item_changes(
                getattr(form, "audit_before", None),
                action_item_snapshot(obj),
            ),
        )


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


@admin.register(ApprovalRequest)
class ApprovalRequestAdmin(admin.ModelAdmin):
    list_display = (
        "action_item",
        "status",
        "requested_by",
        "reviewed_by",
        "created_at",
    )
    list_filter = ("status", "action_item__action_plan__department")
    search_fields = ("action_item__objective", "reason", "review_comment")
    readonly_fields = ("created_at", "updated_at", "reviewed_at")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "title", "read_at", "created_at")
    list_filter = ("read_at", "created_at")
    search_fields = ("recipient__username", "title", "body")
    readonly_fields = ("created_at",)


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "department", "event_type", "description")
    list_filter = ("event_type", "department", "created_at")
    search_fields = ("description", "actor__username", "action_item__objective")
    readonly_fields = (
        "actor",
        "department",
        "action_plan",
        "action_item",
        "event_type",
        "description",
        "changes",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
