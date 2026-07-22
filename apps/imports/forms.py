from django import forms
from django.utils.translation import gettext_lazy as _

from apps.actionplans.models import PlanYear
from apps.departments.models import Department


class WorkbookImportForm(forms.Form):
    workbook = forms.FileField(
        label=_("Excel workbook"),
        help_text=_("Maximum size: 10 MB. Supported format: .xlsx."),
        error_messages={
            "required": _("Choose the .xlsx workbook to import."),
            "invalid": _("Choose a valid Excel workbook."),
        },
    )
    language = forms.ChoiceField(
        label=_("Workbook language"),
        choices=(("fr", _("French")), ("ar", _("Arabic"))),
        error_messages={"required": _("Select the workbook language.")},
    )
    sheet_name = forms.ChoiceField(
        label=_("Sheet to import"),
        choices=(
            ("Bilan N-1", "Bilan N-1"),
            ("Avancement N", "Avancement N"),
            ("Projet N+1", "Projet N+1"),
            ("حصيلة N-1", "حصيلة N-1"),
            ("تتبع N", "تتبع N"),
            ("مشروع N+1", "مشروع N+1"),
        ),
        error_messages={"required": _("Select the worksheet to import.")},
    )
    plan_year = forms.ModelChoiceField(
        label=_("Planning cycle"),
        queryset=PlanYear.objects.none(),
        error_messages={"required": _("Select the destination planning cycle.")},
    )
    department = forms.ModelChoiceField(
        label=_("Department"),
        queryset=Department.objects.none(),
        required=False,
        error_messages={"required": _("Select the destination department.")},
    )

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.fields["plan_year"].queryset = PlanYear.objects.filter(
            active=True,
            closed=False,
        )
        self.fields["department"].queryset = Department.objects.filter(
            active=True,
            code__in=Department.INSTITUTIONAL_CODES,
        )
        if not actor.is_application_admin:
            self.fields.pop("department")
        else:
            self.fields["department"].required = True

    def clean_workbook(self):
        workbook = self.cleaned_data["workbook"]
        if not workbook.name.lower().endswith(".xlsx"):
            raise forms.ValidationError(_("Upload an .xlsx Excel workbook."))
        if workbook.size > 10 * 1024 * 1024:
            raise forms.ValidationError(_("The workbook cannot exceed 10 MB."))
        return workbook

    def clean(self):
        cleaned = super().clean()
        language = cleaned.get("language")
        sheet_name = cleaned.get("sheet_name", "")
        if language == "fr" and sheet_name not in {
            "Bilan N-1",
            "Avancement N",
            "Projet N+1",
        }:
            self.add_error("sheet_name", _("Select a French worksheet."))
        if language == "ar" and sheet_name not in {
            "حصيلة N-1",
            "تتبع N",
            "مشروع N+1",
        }:
            self.add_error("sheet_name", _("Select an Arabic worksheet."))
        return cleaned

    @property
    def selected_department(self):
        if self.actor.is_application_admin:
            return self.cleaned_data.get("department")
        return self.actor.department
