"""Excel report exports."""

from io import BytesIO
from typing import Any

from django.utils.translation import gettext as _
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.actionplans.models import ActionPlan
from apps.reports.data import ReportFilters, action_items_for_report

EXCEL_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
SAFE_TEXT_PREFIXES = ("=", "+", "-", "@")


def action_plans_workbook(*, filters: ReportFilters, actor, language: str = "fr") -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)

    items = list(action_items_for_report(filters=filters, actor=actor))
    for plan_type, label in ActionPlan.PlanType.choices:
        sheet = workbook.create_sheet(title=_sheet_title(str(label), language))
        sheet.freeze_panes = "A2"
        sheet.sheet_view.showGridLines = False
        if language == "ar":
            sheet.sheet_view.rightToLeft = True

        headers = _headers()
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1D4ED8")
            cell.alignment = Alignment(wrap_text=True, vertical="top")

        for item in items:
            if item.action_plan.plan_type != plan_type:
                continue
            sheet.append(
                [
                    item.action_plan.department.code,
                    item.action_plan.department.name_fr,
                    item.action_plan.department.name_ar,
                    item.order,
                    _safe_cell(item.objective),
                    _safe_cell(item.measure),
                    _safe_cell(item.forecast),
                    _safe_cell(item.realization),
                    _progress_value(item.progress_rate),
                    item.deadline,
                    _safe_cell(item.observations),
                    _safe_cell(_indicator_summary(item)),
                ]
            )

        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(
                    wrap_text=True,
                    vertical="top",
                    readingOrder=2 if language == "ar" else 1,
                )
                if language == "ar":
                    cell.font = Font(name="Noto Sans Arabic")
            row[8].number_format = "0.00%"
            row[9].number_format = "yyyy-mm-dd"
        for index, width in enumerate([14, 24, 24, 8, 34, 34, 28, 28, 12, 14, 30, 30], start=1):
            sheet.column_dimensions[get_column_letter(index)].width = width

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _headers() -> list[str]:
    return [
        _("Department code"),
        _("Department (French)"),
        _("Department (Arabic)"),
        _("Order"),
        _("Objective"),
        _("Measure"),
        _("Forecast"),
        _("Realization"),
        _("Progress rate"),
        _("Deadline"),
        _("Observations"),
        _("Indicators"),
    ]


def _sheet_title(label: str, language: str) -> str:
    title = label[:31]
    if language == "ar":
        return title.replace("/", "-")
    return title.replace("/", "-")


def _safe_cell(value: Any) -> str:
    text = str(value or "")
    if text.startswith(SAFE_TEXT_PREFIXES):
        return f"'{text}"
    return text


def _progress_value(value: Any) -> float | None:
    if value is None:
        return None
    return float(value) / 100


def _indicator_summary(item) -> str:
    parts = []
    for indicator in item.indicators.all():
        values = [
            value
            for value in [
                indicator.baseline_value,
                indicator.target_value,
                indicator.achieved_value,
                indicator.text_value,
            ]
            if value not in (None, "")
        ]
        parts.append(f"{indicator.label}: {', '.join(str(value) for value in values)}")
    return "\n".join(parts)
