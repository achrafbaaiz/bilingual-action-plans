from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.actionplans.editing import (
    EDITABLE_STATUSES,
    create_action_item,
    update_action_item,
)
from apps.actionplans.models import (
    ActionItem,
    ActionItemExtraField,
    ActionMeasure,
    ActionPlan,
    Indicator,
    PlanYear,
)
from apps.actionplans.periods import period_definitions
from apps.departments.models import Department


class ActionRecordForm(forms.ModelForm):
    reference_year = forms.IntegerField(
        label=_("Reference year"),
        min_value=2000,
        max_value=2100,
        error_messages={
            "required": _("Enter the planning cycle year."),
            "invalid": _("Enter a four-digit year, for example 2026."),
            "min_value": _("The planning cycle year must be between 2000 and 2100."),
            "max_value": _("The planning cycle year must be between 2000 and 2100."),
        },
        widget=forms.NumberInput(attrs={"inputmode": "numeric", "step": 1}),
    )
    plan_type = forms.ChoiceField(
        label=_("Action year"),
        choices=ActionPlan.PlanType.choices,
        initial=ActionPlan.PlanType.ADVANCEMENT,
        error_messages={"required": _("Select the action period.")},
    )
    department = forms.ModelChoiceField(
        label=_("Department"),
        queryset=Department.objects.none(),
        required=False,
        error_messages={"required": _("Select the department that owns this action.")},
    )
    indicator_label = forms.CharField(
        label=_("Indicator"),
        required=False,
        widget=forms.TextInput(
            attrs={"placeholder": _("How will the result be measured?")}
        ),
    )

    class Meta:
        model = ActionItem
        fields = (
            "objective",
            "deadline",
            "description",
            "forecast",
            "realization",
            "observations",
        )
        labels = {
            "objective": _("Objective"),
            "deadline": _("Action date / deadline"),
            "description": _("Brief description"),
            "forecast": _("Forecast"),
            "realization": _("Realization"),
            "observations": _("Observations"),
        }
        widgets = {
            "objective": forms.TextInput(
                attrs={"placeholder": _("State the result to achieve")}
            ),
            "deadline": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": _("Summarize the current achievements or progress"),
                }
            ),
            "forecast": forms.Textarea(
                attrs={
                    "rows": 2,
                    "placeholder": _("Enter the expected result or target"),
                }
            ),
            "realization": forms.Textarea(
                attrs={
                    "rows": 2,
                    "placeholder": _("Enter the result actually achieved"),
                }
            ),
            "observations": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": _("Add useful context, risks or comments"),
                }
            ),
        }
        error_messages = {
            "objective": {
                "required": _("Enter the objective this action must achieve."),
            },
            "deadline": {
                "invalid": _("Enter a valid action date."),
            },
        }

    def __init__(self, *args, actor, highlight_field=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.show_department_field = actor.is_superuser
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
        if not self.show_department_field:
            self.fields.pop("department")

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

        reference_year = self._selected_reference_year()
        self.selected_plan_year = PlanYear.objects.filter(
            current_year=reference_year
        ).first()
        selected_department = department
        if actor.is_superuser and selected_department is None:
            selected_department = self._selected_department()
        self.selected_action_plan = self._find_selected_action_plan(
            plan_year=self.selected_plan_year,
            department=selected_department,
        )
        self.selected_plan_lock = (
            self.selected_action_plan
            if self.selected_action_plan is not None
            and self.selected_action_plan.status not in EDITABLE_STATUSES
            else None
        )
        if not self.is_bound and not self.instance.pk:
            self.fields["reference_year"].initial = reference_year
        self.period_options = period_definitions(reference_year)
        if highlight_field in self.fields:
            self.fields[highlight_field].highlight_attention = True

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

    def _selected_department(self):
        if self.instance.pk:
            return self.instance.action_plan.department
        value = (
            self.data.get(self.add_prefix("department"))
            if self.is_bound
            else self.initial.get("department")
        )
        try:
            return self.fields["department"].queryset.filter(pk=value).first()
        except (TypeError, ValueError):
            return None

    def _find_selected_action_plan(self, *, plan_year, department):
        if plan_year is None or department is None:
            return None
        plan_type = (
            self.data.get(self.add_prefix("plan_type"))
            if self.is_bound
            else self.initial.get("plan_type")
            or self.fields["plan_type"].initial
        )
        valid_plan_types = {value for value, _label in ActionPlan.PlanType.choices}
        if plan_type not in valid_plan_types:
            return None
        return ActionPlan.objects.filter(
            plan_year=plan_year,
            department=department,
            plan_type=plan_type,
        ).first()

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

        plan_type = cleaned.get("plan_type")
        existing_plan = None
        if existing_cycle is not None and department is not None and plan_type:
            existing_plan = ActionPlan.objects.filter(
                plan_year=existing_cycle,
                department=department,
                plan_type=plan_type,
            ).first()
        if existing_plan and existing_plan.status not in EDITABLE_STATUSES:
            self.add_error(
                "plan_type",
                _(
                    "The %(period)s %(year)s plan for %(department)s is %(status)s "
                    "and is read-only. Select a draft or returned plan before "
                    "creating or changing actions."
                )
                % {
                    "period": existing_plan.get_plan_type_display(),
                    "year": existing_plan.expected_calendar_year,
                    "department": existing_plan.department,
                    "status": existing_plan.get_status_display(),
                },
            )

        indicator_label = cleaned.get("indicator_label", "").strip()
        if plan_type == ActionPlan.PlanType.PROJECT and not indicator_label:
            self.add_error(
                "indicator_label",
                _("Next-year project actions require a KPI."),
            )
        if plan_type == ActionPlan.PlanType.PROJECT and not (
            cleaned.get("forecast") or ""
        ).strip():
            self.add_error(
                "forecast",
                _("Enter the forecast planned for this project action."),
            )
        if plan_type == ActionPlan.PlanType.BILAN and not (
            cleaned.get("realization") or ""
        ).strip():
            self.add_error(
                "realization",
                _("Enter the realization recorded for this bilan action."),
            )
        self.department = department
        return cleaned

    def save_record(self, *, measure_summary: str, measure_progress_rate):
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
            fields["measure"] = measure_summary
            fields["measure_progress_rate"] = measure_progress_rate
            fields["progress_rate"] = measure_progress_rate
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
        indicator.full_clean()
        indicator.save()


class ActionMeasureForm(forms.ModelForm):
    progress_rate = forms.DecimalField(
        label=_("Progress"),
        required=True,
        min_value=Decimal("0"),
        max_value=Decimal("999.99"),
        decimal_places=2,
        help_text=_(
            "Enter a percentage between 0 and 999.99. "
            "Values above 100 mean the target was exceeded."
        ),
        error_messages={
            "required": _("Enter the progress for this measure."),
            "invalid": _(
                "Enter a valid percentage, for example 75 or 120.50."
            ),
            "min_value": _("Progress cannot be negative."),
            "max_value": _("Progress cannot exceed 999.99 percent."),
            "max_decimal_places": _(
                "Use at most two digits after the decimal separator."
            ),
        },
        widget=forms.NumberInput(
            attrs={
                "min": 0,
                "max": 999.99,
                "step": "0.01",
                "inputmode": "decimal",
            },
        ),
    )

    class Meta:
        model = ActionMeasure
        fields = ("description", "progress_rate")
        labels = {
            "description": _("Measure"),
            "progress_rate": _("Progress"),
        }
        widgets = {
            "description": forms.Textarea(
                attrs={"rows": 2, "placeholder": _("Describe the measure")}
            ),
        }
        error_messages = {
            "description": {
                "required": _("Describe the measure to be carried out."),
            },
        }


ActionMeasureFormSet = inlineformset_factory(
    ActionItem,
    ActionMeasure,
    form=ActionMeasureForm,
    fields=("description", "progress_rate"),
    extra=0,
    min_num=1,
    validate_min=True,
    can_delete=True,
    can_order=True,
)


def measure_formset_summary(formset) -> tuple[str, object]:
    active_forms = [
        form
        for form in formset.forms
        if form.cleaned_data and not form.cleaned_data.get("DELETE")
    ]
    descriptions = [form.cleaned_data["description"].strip() for form in active_forms]
    progress_values = [form.cleaned_data["progress_rate"] for form in active_forms]
    average = (
        (sum(progress_values, Decimal("0")) / Decimal(len(progress_values))).quantize(
            Decimal("0.01")
        )
        if progress_values
        else None
    )
    return "\n".join(descriptions), average


def save_ordered_measures(formset, item: ActionItem) -> None:
    active_forms = [
        (position, form)
        for position, form in enumerate(formset.forms)
        if form.cleaned_data and not form.cleaned_data.get("DELETE")
    ]
    active_forms.sort(
        key=lambda row: (
            row[1].cleaned_data.get("ORDER")
            if row[1].cleaned_data.get("ORDER") is not None
            else row[0]
        )
    )

    with transaction.atomic():
        existing = item.measures.select_for_update()
        existing.update(order=F("order") + 1000000)
        retained_ids = []
        for order, (_position, form) in enumerate(active_forms, start=1):
            measure = form.save(commit=False)
            measure.action_item = item
            measure.order = order
            measure.full_clean()
            measure.save()
            retained_ids.append(measure.pk)
        existing.exclude(pk__in=retained_ids).delete()
        item._prefetched_objects_cache = {}
        item.synchronize_measure_summary()


class ActionItemExtraFieldForm(forms.ModelForm):
    class Meta:
        model = ActionItemExtraField
        fields = ("label", "value")
        widgets = {
            "label": forms.TextInput(
                attrs={"placeholder": _("Field name, for example Partner")}
            ),
            "value": forms.Textarea(
                attrs={"rows": 2, "placeholder": _("Field value")}
            ),
        }
        error_messages = {
            "label": {
                "required": _("Enter a name for this additional field."),
            },
            "value": {
                "required": _("Enter the value for this additional field."),
            },
        }


class BaseActionItemExtraFieldFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        labels = set()
        for form in self.forms:
            cleaned = form.cleaned_data
            if not cleaned or cleaned.get("DELETE"):
                continue
            normalized_label = cleaned["label"].strip().casefold()
            if normalized_label in labels:
                form.add_error("label", _("Each additional field name must be unique."))
            labels.add(normalized_label)


ActionItemExtraFieldFormSet = inlineformset_factory(
    ActionItem,
    ActionItemExtraField,
    form=ActionItemExtraFieldForm,
    formset=BaseActionItemExtraFieldFormSet,
    fields=("label", "value"),
    extra=0,
    can_delete=True,
    can_order=True,
)


def save_ordered_extra_fields(formset, item: ActionItem) -> None:
    active_forms = [
        (position, form)
        for position, form in enumerate(formset.forms)
        if form.cleaned_data and not form.cleaned_data.get("DELETE")
    ]
    active_forms.sort(
        key=lambda row: (
            row[1].cleaned_data.get("ORDER")
            if row[1].cleaned_data.get("ORDER") is not None
            else row[0]
        )
    )

    with transaction.atomic():
        existing = item.extra_fields.select_for_update()
        existing.update(order=F("order") + 1000000)
        retained_ids = []
        for order, (_position, form) in enumerate(active_forms, start=1):
            extra_field = form.save(commit=False)
            extra_field.action_item = item
            extra_field.order = order
            extra_field.full_clean()
            extra_field.save()
            retained_ids.append(extra_field.pk)
        existing.exclude(pk__in=retained_ids).delete()


class ApprovalRequestForm(forms.Form):
    reason = forms.CharField(
        label=_("Reason for approval"),
        error_messages={
            "required": _("Explain why this action requires approval."),
        },
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class ApprovalReviewForm(forms.Form):
    decision = forms.ChoiceField(
        label=_("Decision"),
        choices=(("approve", _("Approve")), ("reject", _("Reject"))),
        error_messages={"required": _("Select an approval decision.")},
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
        error_messages={"required": _("Select a plan decision.")},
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
