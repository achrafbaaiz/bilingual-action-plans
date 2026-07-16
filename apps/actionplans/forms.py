from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.actionplans.editing import (
    EDITABLE_STATUSES,
    create_action_item,
    update_action_item,
)
from apps.actionplans.models import ActionItem, ActionPlan, Indicator, PlanYear
from apps.actionplans.periods import period_definitions
from apps.departments.models import Department


CATEGORIES_BY_DEPARTMENT = {
    Department.Code.STUDIES: {
        ActionItem.TrackingCategory.STUDENT_ENROLLMENT,
        ActionItem.TrackingCategory.ACADEMIC_CALENDAR,
        ActionItem.TrackingCategory.PEDAGOGICAL_VALIDATION,
        ActionItem.TrackingCategory.GRADES,
        ActionItem.TrackingCategory.OTHER,
    },
    Department.Code.RESEARCH: {
        ActionItem.TrackingCategory.RESEARCH_GRANT,
        ActionItem.TrackingCategory.RESEARCH_MILESTONE,
        ActionItem.TrackingCategory.PHD_TRACKING,
        ActionItem.TrackingCategory.PUBLICATION,
        ActionItem.TrackingCategory.OTHER,
    },
    Department.Code.CONTINUING_EDUCATION: {
        ActionItem.TrackingCategory.TRAINEE_REGISTRATION,
        ActionItem.TrackingCategory.CORPORATE_PARTNERSHIP,
        ActionItem.TrackingCategory.PROGRAM_BILLING,
        ActionItem.TrackingCategory.CONTINUING_PROGRAM,
        ActionItem.TrackingCategory.OTHER,
    },
    Department.Code.GENERAL_SECRETARIAT: {
        ActionItem.TrackingCategory.BUDGET,
        ActionItem.TrackingCategory.HUMAN_RESOURCES,
        ActionItem.TrackingCategory.FACILITIES,
        ActionItem.TrackingCategory.ADMINISTRATION,
        ActionItem.TrackingCategory.OTHER,
    },
}


class ActionRecordForm(forms.ModelForm):
    reference_year = forms.IntegerField(
        label=_("Reference year"),
        min_value=2000,
        max_value=2100,
        widget=forms.NumberInput(attrs={"inputmode": "numeric", "step": 1}),
    )
    plan_type = forms.ChoiceField(
        label=_("Action year"),
        choices=ActionPlan.PlanType.choices,
        initial=ActionPlan.PlanType.ADVANCEMENT,
    )
    department = forms.ModelChoiceField(
        label=_("Department"),
        queryset=Department.objects.none(),
        required=False,
    )
    indicator_label = forms.CharField(label=_("KPI label"), required=False)
    indicator_unit = forms.CharField(label=_("KPI unit"), required=False)
    indicator_target = forms.DecimalField(
        label=_("KPI target"),
        required=False,
        min_value=0,
    )
    indicator_achieved = forms.DecimalField(
        label=_("KPI achieved"),
        required=False,
        min_value=0,
    )

    class Meta:
        model = ActionItem
        fields = (
            "category",
            "objective",
            "measure",
            "responsible",
            "description",
            "forecast",
            "realization",
            "progress_rate",
            "deadline",
            "budget_amount",
            "observations",
        )
        widgets = {
            "objective": forms.TextInput(),
            "measure": forms.Textarea(attrs={"rows": 3}),
            "description": forms.Textarea(attrs={"rows": 3}),
            "forecast": forms.Textarea(attrs={"rows": 2}),
            "realization": forms.Textarea(attrs={"rows": 2}),
            "observations": forms.Textarea(attrs={"rows": 3}),
            "deadline": forms.DateInput(attrs={"type": "date"}),
            "progress_rate": forms.NumberInput(attrs={"min": 0, "max": 100}),
            "budget_amount": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.fields["department"].queryset = Department.objects.filter(
            active=True,
            code__in=Department.INSTITUTIONAL_CODES,
        )
        self.fields["department"].required = actor.is_superuser

        department = (
            self.instance.action_plan.department
            if self.instance.pk
            else actor.department
        )
        if not actor.is_superuser:
            self.fields.pop("department")
        self._limit_categories(department)

        user_model = get_user_model()
        responsible_users = user_model.objects.filter(is_active=True)
        if department is not None:
            responsible_users = responsible_users.filter(department=department)
        self.fields["responsible"].queryset = responsible_users.order_by(
            "first_name", "last_name", "username"
        )

        if self.instance.pk:
            self.fields["reference_year"].initial = (
                self.instance.action_plan.plan_year.current_year
            )
            self.fields["plan_type"].initial = self.instance.action_plan.plan_type
            self.fields["reference_year"].disabled = True
            self.fields["plan_type"].disabled = True
            if "department" in self.fields:
                self.fields["department"].initial = self.instance.action_plan.department
                self.fields["department"].disabled = True
            indicator = self.instance.indicators.first()
            if indicator is not None:
                self.fields["indicator_label"].initial = indicator.label
                self.fields["indicator_unit"].initial = indicator.unit
                self.fields["indicator_target"].initial = indicator.target_value
                self.fields["indicator_achieved"].initial = indicator.achieved_value

        reference_year = self._selected_reference_year()
        self.selected_plan_year = PlanYear.objects.filter(
            current_year=reference_year
        ).first()
        if not self.is_bound and not self.instance.pk:
            self.fields["reference_year"].initial = reference_year
        self.period_options = period_definitions(reference_year)

    def _selected_reference_year(self) -> int:
        if self.is_bound:
            value = self.data.get(self.add_prefix("reference_year"))
        elif self.instance.pk:
            return self.instance.action_plan.plan_year.current_year
        else:
            value = self.initial.get("reference_year")
        try:
            year = int(value)
        except (TypeError, ValueError):
            year = timezone.localdate().year
        if 2000 <= year <= 2100:
            return year
        return timezone.localdate().year

    def _limit_categories(self, department):
        if department is None or self.actor.is_superuser:
            return
        allowed = CATEGORIES_BY_DEPARTMENT.get(
            department.code,
            {ActionItem.TrackingCategory.OTHER},
        )
        self.fields["category"].choices = [
            choice
            for choice in ActionItem.TrackingCategory.choices
            if choice[0] in allowed
        ]

    def clean(self):
        cleaned = super().clean()
        department = (
            cleaned.get("department") if self.actor.is_superuser else self.actor.department
        )
        if department is None:
            raise ValidationError(_("Your account must be assigned to a department."))

        reference_year = cleaned.get("reference_year")
        existing_cycle = PlanYear.objects.filter(current_year=reference_year).first()
        if existing_cycle and (existing_cycle.closed or not existing_cycle.active):
            self.add_error(
                "reference_year",
                _("This planning year is closed and cannot receive new actions."),
            )

        category = cleaned.get("category")
        allowed = CATEGORIES_BY_DEPARTMENT.get(department.code)
        if allowed and category not in allowed:
            self.add_error("category", _("This category does not belong to the department."))

        responsible = cleaned.get("responsible")
        if responsible and responsible.department_id != department.id:
            self.add_error(
                "responsible",
                _("The responsible person must belong to the same department."),
            )
        indicator_label = cleaned.get("indicator_label", "").strip()
        indicator_values = (
            cleaned.get("indicator_target"),
            cleaned.get("indicator_achieved"),
        )
        if indicator_label and not any(value is not None for value in indicator_values):
            self.add_error(
                "indicator_target",
                _("Enter a target or achieved value for the KPI."),
            )
        if (
            cleaned.get("plan_type") == ActionPlan.PlanType.PROJECT
            and not indicator_label
        ):
            self.add_error(
                "indicator_label",
                _("Next-year project actions require a KPI."),
            )
        self.department = department
        return cleaned

    def save_record(self):
        plan_type = self.cleaned_data["plan_type"]
        with transaction.atomic():
            plan_year, _created = PlanYear.objects.get_or_create(
                current_year=self.cleaned_data["reference_year"],
                defaults={"active": True, "closed": False},
            )
            plan, _created = ActionPlan.objects.get_or_create(
                plan_year=plan_year,
                department=self.department,
                plan_type=plan_type,
            )
            if plan.status not in EDITABLE_STATUSES:
                raise ValidationError(
                    _(
                        "The selected plan is no longer editable. "
                        "Use a draft or returned plan."
                    )
                )

            fields = {name: self.cleaned_data[name] for name in self.Meta.fields}
            if self.instance.pk:
                item = update_action_item(self.instance, actor=self.actor, **fields)
            else:
                item = create_action_item(plan, actor=self.actor, **fields)
            self._save_primary_indicator(item)
        return item

    def _save_primary_indicator(self, item: ActionItem) -> None:
        label = self.cleaned_data.get("indicator_label", "").strip()
        indicator = item.indicators.first()
        if not label:
            if indicator is not None:
                indicator.delete()
            return
        if indicator is None:
            indicator = Indicator(action_item=item)
        indicator.label = label
        indicator.unit = self.cleaned_data.get("indicator_unit", "").strip()
        indicator.target_value = self.cleaned_data.get("indicator_target")
        indicator.achieved_value = self.cleaned_data.get("indicator_achieved")
        indicator.full_clean()
        indicator.save()


class ApprovalRequestForm(forms.Form):
    reason = forms.CharField(
        label=_("Reason for approval"),
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class ApprovalReviewForm(forms.Form):
    decision = forms.ChoiceField(
        label=_("Decision"),
        choices=(("approve", _("Approve")), ("reject", _("Reject"))),
    )
    comment = forms.CharField(
        label=_("Comment"),
        required=False,
        help_text=_("Required when rejecting."),
        widget=forms.Textarea(
            attrs={"rows": 3, "data-conditionally-required": ""},
        ),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == "reject" and not cleaned.get("comment", "").strip():
            self.add_error("comment", _("A comment is required when rejecting a request."))
        return cleaned


class PlanReviewForm(forms.Form):
    decision = forms.ChoiceField(
        label=_("Decision"),
        choices=(("validate", _("Validate")), ("return", _("Return"))),
    )
    reason = forms.CharField(
        label=_("Return reason"),
        required=False,
        help_text=_("Required when returning the plan."),
        widget=forms.Textarea(
            attrs={"rows": 3, "data-conditionally-required": ""},
        ),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == "return" and not cleaned.get("reason", "").strip():
            self.add_error("reason", _("A return reason is required."))
        return cleaned
