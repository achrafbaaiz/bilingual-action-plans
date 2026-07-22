"""Excel report exports."""

from io import BytesIO
from typing import Any

from django.utils import translation
from django.utils.translation import gettext as _
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from apps.actionplans.models import ActionPlan
from apps.reports.data import ReportFilters, action_items_for_report

EXCEL_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
SAFE_TEXT_PREFIXES = ("=", "+", "-", "@")
ACTION_SHEET_WIDTHS = {
    ActionPlan.PlanType.BILAN: (10, 42, 38, 25, 18, 18, 38),
    ActionPlan.PlanType.ADVANCEMENT: (10, 42, 46, 46, 18, 38),
    ActionPlan.PlanType.PROJECT: (10, 42, 46, 25, 20, 38),
}
ACTION_HEADER_FILL = PatternFill("solid", fgColor="27624F")
ACTION_SECTION_FILL = PatternFill("solid", fgColor="DDECE6")
ACTION_LABEL_FILL = PatternFill("solid", fgColor="F1F5F3")
ACTION_NUMBER_FILL = PatternFill("solid", fgColor="E7EFEA")
ACTION_BORDER = Border(
    left=Side(style="thin", color="9CAAA4"),
    right=Side(style="thin", color="9CAAA4"),
    top=Side(style="thin", color="9CAAA4"),
    bottom=Side(style="thin", color="9CAAA4"),
)


def action_plans_workbook(*, filters: ReportFilters, actor, language: str = "fr") -> bytes:
    """Export the selected scope using the institution's period-specific tables."""
    with translation.override(language):
        workbook = Workbook()
        workbook.remove(workbook.active)
        items = list(action_items_for_report(filters=filters, actor=actor))
        plan_types = (
            (filters.plan_type,)
            if filters.plan_type is not None
            else tuple(value for value, _label in ActionPlan.PlanType.choices)
        )
        for plan_type in plan_types:
            _append_institutional_report_sheet(
                workbook,
                filters=filters,
                items=[
                    item
                    for item in items
                    if item.action_plan.plan_type == plan_type
                ],
                plan_type=plan_type,
                language=language,
            )

        output = BytesIO()
        workbook.save(output)
        return output.getvalue()


def _append_institutional_report_sheet(
    workbook,
    *,
    filters: ReportFilters,
    items: list,
    plan_type: str,
    language: str,
) -> None:
    sheet = workbook.create_sheet(
        title=_institutional_period_sheet_title(
            filters.plan_year,
            plan_type,
        )
    )
    widths = ACTION_SHEET_WIDTHS[plan_type]
    column_count = len(widths)
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width

    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "A8"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.page_margins.left = 0.25
    sheet.page_margins.right = 0.25
    sheet.page_margins.top = 0.35
    sheet.page_margins.bottom = 0.35
    if language == "ar":
        sheet.sheet_view.rightToLeft = True

    sheet.merge_cells(start_row=3, start_column=1, end_row=4, end_column=column_count)
    title = sheet.cell(
        row=3,
        column=1,
        value=_institutional_period_title(filters.plan_year, plan_type),
    )
    title.font = Font(size=18, bold=True, color="20332C")
    title.alignment = _action_alignment(language, horizontal="center")
    sheet.row_dimensions[3].height = 28
    sheet.row_dimensions[4].height = 28

    sheet.merge_cells(start_row=5, start_column=1, end_row=5, end_column=column_count)
    subtitle = sheet.cell(
        row=5,
        column=1,
        value=_report_scope_label(filters, language),
    )
    subtitle.font = Font(size=11, italic=True, color="53655E")
    subtitle.alignment = _action_alignment(language, horizontal="center")
    sheet.row_dimensions[5].height = 22

    header_row = 7
    for column, value in enumerate(
        _institutional_period_headers(filters.plan_year, plan_type),
        start=1,
    ):
        cell = sheet.cell(row=header_row, column=column, value=value)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = ACTION_HEADER_FILL
        cell.border = ACTION_BORDER
        cell.alignment = _action_alignment(language, horizontal="center")
    sheet.row_dimensions[header_row].height = 52

    row = header_row + 1
    show_department_rows = (
        filters.department is None
        and len({item.action_plan.department_id for item in items}) > 1
    )
    current_department_id = None
    for action_number, item in enumerate(items, start=1):
        if show_department_rows and item.action_plan.department_id != current_department_id:
            current_department_id = item.action_plan.department_id
            sheet.merge_cells(
                start_row=row,
                start_column=1,
                end_row=row,
                end_column=column_count,
            )
            department_cell = sheet.cell(
                row=row,
                column=1,
                value=_safe_cell(
                    f"{item.action_plan.department.code} · "
                    f"{_department_name(item, language)}"
                ),
            )
            department_cell.font = Font(bold=True, color="215442")
            department_cell.fill = ACTION_SECTION_FILL
            department_cell.border = ACTION_BORDER
            department_cell.alignment = _action_alignment(language)
            sheet.row_dimensions[row].height = 24
            row += 1
        measures = list(item.measures.all()) or [None]
        first_row = row
        for measure in measures:
            values, percentage_columns = _institutional_measure_row(item, measure)
            values = (action_number, *values[1:])
            for column, value in enumerate(values, start=1):
                cell = sheet.cell(row=row, column=column, value=_excel_cell(value))
                cell.border = ACTION_BORDER
                cell.alignment = _action_alignment(
                    language,
                    horizontal=(
                        "center" if column in {1} | percentage_columns else None
                    ),
                )
                if language == "ar":
                    cell.font = Font(name="Noto Sans Arabic")
                if column in percentage_columns and value is not None:
                    cell.number_format = "0.00%"
            sheet.cell(row=row, column=1).fill = ACTION_NUMBER_FILL
            sheet.row_dimensions[row].height = 72
            row += 1

        last_row = row - 1
        if last_row > first_row:
            for column in (1, 2):
                sheet.merge_cells(
                    start_row=first_row,
                    start_column=column,
                    end_row=last_row,
                    end_column=column,
                )
        sheet.cell(row=first_row, column=1).alignment = _action_alignment(
            language,
            horizontal="center",
        )
        objective = sheet.cell(row=first_row, column=2)
        objective.font = Font(bold=True, color="24342E")
        if language == "ar":
            objective.font = Font(
                name="Noto Sans Arabic",
                bold=True,
                color="24342E",
            )
        objective.alignment = _action_alignment(language)

    final_row = _append_consolidated_extra_fields(
        sheet,
        row=row + 1,
        items=items,
        column_count=column_count,
        language=language,
    )
    sheet.print_title_rows = f"{header_row}:{header_row}"
    sheet.print_area = f"A3:{get_column_letter(column_count)}{max(header_row, final_row - 1)}"


def _append_consolidated_extra_fields(
    sheet,
    *,
    row: int,
    items: list,
    column_count: int,
    language: str,
) -> int:
    extra_rows = [
        (item, field)
        for item in items
        for field in item.extra_fields.all()
    ]
    if not extra_rows:
        return row

    sheet.merge_cells(
        start_row=row,
        start_column=1,
        end_row=row,
        end_column=column_count,
    )
    heading = sheet.cell(row=row, column=1, value=_("Additional information"))
    heading.font = Font(bold=True, color="215442")
    heading.fill = ACTION_SECTION_FILL
    heading.alignment = _action_alignment(language)
    heading.border = ACTION_BORDER
    sheet.row_dimensions[row].height = 24
    row += 1

    for item, field in extra_rows:
        sheet.merge_cells(
            start_row=row,
            start_column=1,
            end_row=row,
            end_column=2,
        )
        sheet.merge_cells(
            start_row=row,
            start_column=4,
            end_row=row,
            end_column=column_count,
        )
        objective = sheet.cell(
            row=row,
            column=1,
            value=_safe_cell(
                f"{item.action_plan.department.code} · {item.objective}"
            ),
        )
        label = sheet.cell(row=row, column=3, value=_safe_cell(field.label))
        value = sheet.cell(row=row, column=4, value=_safe_cell(field.value))
        label.fill = ACTION_LABEL_FILL
        label.font = Font(bold=True, color="53655E")
        for cell in (objective, label, value):
            cell.border = ACTION_BORDER
            cell.alignment = _action_alignment(language)
        sheet.row_dimensions[row].height = 34
        row += 1
    return row


def _institutional_period_sheet_title(plan_year, plan_type: str) -> str:
    year = _period_calendar_year(plan_year, plan_type)
    labels = {
        ActionPlan.PlanType.BILAN: _("Bilan %(year)s"),
        ActionPlan.PlanType.ADVANCEMENT: _("Progress %(year)s"),
        ActionPlan.PlanType.PROJECT: _("Programming %(year)s"),
    }
    return _sheet_title(labels[plan_type] % {"year": year}, "fr")


def _institutional_period_title(plan_year, plan_type: str) -> str:
    year = _period_calendar_year(plan_year, plan_type)
    titles = {
        ActionPlan.PlanType.BILAN: _(
            "Achievement report for programs and projects carried out in %(year)s"
        ),
        ActionPlan.PlanType.ADVANCEMENT: _(
            "Progress status of the institutional action program for %(year)s"
        ),
        ActionPlan.PlanType.PROJECT: _(
            "Institutional action program for %(year)s"
        ),
    }
    return titles[plan_type] % {"year": year}


def _institutional_period_headers(plan_year, plan_type: str) -> tuple[str, ...]:
    year = _period_calendar_year(plan_year, plan_type)
    headers = {
        ActionPlan.PlanType.BILAN: (
            _("No."),
            _("Objective"),
            _("Measures taken"),
            _("Monitoring indicator"),
            _("Forecasts"),
            _("Achievements"),
            _("Observations"),
        ),
        ActionPlan.PlanType.ADVANCEMENT: (
            _("No."),
            _("Objective"),
            _("Action program - Measures and actions undertaken"),
            _("Brief description of achievements / progress status"),
            _("Completion rate"),
            _("Observations"),
        ),
        ActionPlan.PlanType.PROJECT: (
            _("No."),
            _("Objectives set for %(year)s") % {"year": year},
            _("Operational measures and actions"),
            _("Monitoring indicator"),
            _("Forecasts"),
            _("Observations"),
        ),
    }
    return headers[plan_type]


def _period_calendar_year(plan_year, plan_type: str) -> int:
    return {
        ActionPlan.PlanType.BILAN: plan_year.previous_year,
        ActionPlan.PlanType.ADVANCEMENT: plan_year.current_year,
        ActionPlan.PlanType.PROJECT: plan_year.next_year,
    }[plan_type]


def _report_scope_label(filters: ReportFilters, language: str) -> str:
    if filters.department is None:
        return str(_("All visible departments"))
    if language == "ar":
        return filters.department.name_ar
    return filters.department.name_fr


def action_item_workbook(*, item, language: str = "fr") -> bytes:
    with translation.override(language):
        return _institutional_action_item_workbook(item=item, language=language)


def _institutional_action_item_workbook(*, item, language: str) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    plan_type = item.action_plan.plan_type
    sheet.title = _institutional_sheet_title(item)
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "A8"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.page_margins.left = 0.25
    sheet.page_margins.right = 0.25
    sheet.page_margins.top = 0.35
    sheet.page_margins.bottom = 0.35
    if language == "ar":
        sheet.sheet_view.rightToLeft = True

    widths = ACTION_SHEET_WIDTHS[plan_type]
    column_count = len(widths)
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width

    sheet.merge_cells(start_row=3, start_column=1, end_row=4, end_column=column_count)
    title = sheet.cell(row=3, column=1, value=_institutional_title(item))
    title.font = Font(size=18, bold=True, color="20332C")
    title.alignment = _action_alignment(language, horizontal="center")
    sheet.row_dimensions[3].height = 28
    sheet.row_dimensions[4].height = 28

    sheet.merge_cells(start_row=5, start_column=1, end_row=5, end_column=column_count)
    subtitle = sheet.cell(
        row=5,
        column=1,
        value=" · ".join(
            (
                _department_name(item, language),
                str(item.action_plan.get_status_display()),
            )
        ),
    )
    subtitle.font = Font(size=11, italic=True, color="53655E")
    subtitle.alignment = _action_alignment(language, horizontal="center")
    sheet.row_dimensions[5].height = 22

    header_row = 7
    for column, value in enumerate(_institutional_headers(item), start=1):
        cell = sheet.cell(row=header_row, column=column, value=value)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = ACTION_HEADER_FILL
        cell.border = ACTION_BORDER
        cell.alignment = _action_alignment(language, horizontal="center")
    sheet.row_dimensions[header_row].height = 52

    measures = list(item.measures.all())
    measure_rows = measures or [None]
    first_data_row = header_row + 1
    for offset, measure in enumerate(measure_rows):
        row = first_data_row + offset
        values, percentage_columns = _institutional_measure_row(
            item,
            measure,
        )
        for column, value in enumerate(values, start=1):
            cell = sheet.cell(row=row, column=column, value=_excel_cell(value))
            cell.border = ACTION_BORDER
            cell.alignment = _action_alignment(
                language,
                horizontal="center" if column in {1} | percentage_columns else None,
            )
            if column in percentage_columns and value is not None:
                cell.number_format = "0.00%"
        sheet.cell(row=row, column=1).fill = ACTION_NUMBER_FILL
        sheet.row_dimensions[row].height = 72

    last_data_row = first_data_row + len(measure_rows) - 1
    if last_data_row > first_data_row:
        sheet.merge_cells(
            start_row=first_data_row,
            start_column=1,
            end_row=last_data_row,
            end_column=1,
        )
        sheet.merge_cells(
            start_row=first_data_row,
            start_column=2,
            end_row=last_data_row,
            end_column=2,
        )
    for column in (1, 2):
        cell = sheet.cell(row=first_data_row, column=column)
        cell.alignment = _action_alignment(language, horizontal="center")
        if column == 2:
            cell.font = Font(bold=True, color="24342E")

    final_row = _append_action_metadata(
        sheet,
        row=last_data_row + 2,
        item=item,
        column_count=column_count,
        language=language,
    )
    sheet.print_title_rows = f"{header_row}:{header_row}"
    sheet.print_area = f"A3:{get_column_letter(column_count)}{final_row - 1}"
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _institutional_sheet_title(item) -> str:
    year = item.action_plan.expected_calendar_year
    labels = {
        ActionPlan.PlanType.BILAN: _("Bilan %(year)s"),
        ActionPlan.PlanType.ADVANCEMENT: _("Progress %(year)s"),
        ActionPlan.PlanType.PROJECT: _("Project %(year)s"),
    }
    return _sheet_title(labels[item.action_plan.plan_type] % {"year": year}, "fr")


def _institutional_title(item) -> str:
    year = item.action_plan.expected_calendar_year
    titles = {
        ActionPlan.PlanType.BILAN: _(
            "Achievement report for programs and projects carried out in %(year)s"
        ),
        ActionPlan.PlanType.ADVANCEMENT: _(
            "Progress status of the institutional action program for %(year)s"
        ),
        ActionPlan.PlanType.PROJECT: _(
            "Institutional action program for %(year)s"
        ),
    }
    return titles[item.action_plan.plan_type] % {"year": year}


def _institutional_headers(item) -> tuple[str, ...]:
    year = item.action_plan.expected_calendar_year
    headers = {
        ActionPlan.PlanType.BILAN: (
            _("No."),
            _("Objective"),
            _("Measures taken"),
            _("Monitoring indicator"),
            _("Forecasts"),
            _("Achievements"),
            _("Observations"),
        ),
        ActionPlan.PlanType.ADVANCEMENT: (
            _("No."),
            _("Objective"),
            _("Action program - Measures and actions undertaken"),
            _("Brief description of achievements / progress status"),
            _("Completion rate"),
            _("Observations"),
        ),
        ActionPlan.PlanType.PROJECT: (
            _("No."),
            _("Objectives set for %(year)s") % {"year": year},
            _("Operational measures and actions"),
            _("Monitoring indicator"),
            _("Forecasts"),
            _("Observations"),
        ),
    }
    return headers[item.action_plan.plan_type]


def _institutional_measure_row(item, measure) -> tuple[tuple[Any, ...], set[int]]:
    description = measure.description if measure is not None else item.measure
    progress = (
        measure.progress_rate
        if measure is not None
        else item.effective_measure_progress_rate
    )
    indicators = list(item.indicators.all())
    indicator = indicators[0] if indicators else None
    indicator_label = "\n".join(entry.label for entry in indicators)
    common = (item.order, item.objective, description)

    if item.action_plan.plan_type == ActionPlan.PlanType.ADVANCEMENT:
        return (
            (*common, item.description, _progress_value(progress), item.observations),
            {5},
        )

    if item.action_plan.plan_type == ActionPlan.PlanType.PROJECT:
        forecast = (
            indicator.target_value
            if indicator is not None and indicator.target_value is not None
            else item.forecast
        )
        return ((*common, indicator_label, forecast, item.observations), set())

    forecast = (
        indicator.target_value
        if indicator is not None and indicator.target_value is not None
        else item.forecast
    )
    realization = (
        indicator.achieved_value
        if indicator is not None and indicator.achieved_value is not None
        else item.realization
    )
    percentage_columns = set()
    if forecast in (None, "") and progress is not None:
        forecast = 1
        percentage_columns.add(5)
    if realization in (None, "") and progress is not None:
        realization = _progress_value(progress)
        percentage_columns.add(6)
    return (
        (*common, indicator_label, forecast, realization, item.observations),
        percentage_columns,
    )


def _append_action_metadata(
    sheet,
    *,
    row: int,
    item,
    column_count: int,
    language: str,
) -> int:
    sheet.merge_cells(
        start_row=row,
        start_column=1,
        end_row=row,
        end_column=column_count,
    )
    heading = sheet.cell(row=row, column=1, value=_("Action file information"))
    heading.font = Font(bold=True, color="215442")
    heading.fill = ACTION_SECTION_FILL
    heading.alignment = _action_alignment(language)
    heading.border = ACTION_BORDER
    sheet.row_dimensions[row].height = 24
    row += 1

    details = [
        (_("Department"), _department_name(item, language), None),
        (_("Plan type"), item.action_plan.get_plan_type_display(), None),
        (_("Status"), item.action_plan.get_status_display(), None),
        (_("Responsible"), _responsible_name(item), None),
        (_("Deadline"), item.deadline, "yyyy-mm-dd"),
        (_("Tracking category"), item.get_category_display(), None),
        (_("Objective progress"), _progress_value(item.progress_rate), "0.00%"),
        (
            _("Average measure progress"),
            _progress_value(item.effective_measure_progress_rate),
            "0.00%",
        ),
        (
            _("Last update"),
            item.updated_at.replace(tzinfo=None),
            "yyyy-mm-dd hh:mm",
        ),
    ]
    if item.budget_amount is not None:
        details.append((_("Budget"), item.budget_amount, None))
    for measure in item.measures.all():
        details.append(
            (
                _("Measure %(order)s progress") % {"order": measure.order},
                _progress_value(measure.progress_rate),
                "0.00%",
            )
        )
    for number, indicator in enumerate(item.indicators.all(), start=1):
        details.append(
            (
                _("Indicator %(number)s") % {"number": number},
                indicator.label,
                None,
            )
        )
        indicator_values = (
            (_("Unit"), indicator.unit),
            (_("Baseline"), indicator.baseline_value),
            (_("Target"), indicator.target_value),
            (_("Achieved"), indicator.achieved_value),
            (_("Text value"), indicator.text_value),
        )
        details.extend(
            (
                _("Indicator %(number)s - %(field)s")
                % {"number": number, "field": field},
                value,
                None,
            )
            for field, value in indicator_values
            if value not in (None, "")
        )
    details.extend(
        (field.label, field.value, None) for field in item.extra_fields.all()
    )

    label_end = 2
    for label, value, number_format in details:
        sheet.merge_cells(
            start_row=row,
            start_column=1,
            end_row=row,
            end_column=label_end,
        )
        sheet.merge_cells(
            start_row=row,
            start_column=label_end + 1,
            end_row=row,
            end_column=column_count,
        )
        label_cell = sheet.cell(row=row, column=1, value=_safe_cell(label))
        value_cell = sheet.cell(row=row, column=label_end + 1, value=_excel_cell(value))
        label_cell.font = Font(bold=True, color="53655E")
        label_cell.fill = ACTION_LABEL_FILL
        for cell in (label_cell, value_cell):
            cell.border = ACTION_BORDER
            cell.alignment = _action_alignment(language)
        if number_format and value is not None:
            value_cell.number_format = number_format
        sheet.row_dimensions[row].height = 28
        row += 1
    return row


def _excel_cell(value: Any):
    if isinstance(value, str):
        return _safe_cell(value)
    return value


def _action_alignment(language: str, *, horizontal: str | None = None):
    return Alignment(
        horizontal=horizontal or ("right" if language == "ar" else "left"),
        vertical="top",
        wrap_text=True,
        readingOrder=2 if language == "ar" else 1,
    )


def _department_name(item, language: str) -> str:
    department = item.action_plan.department
    return department.name_ar if language == "ar" else department.name_fr


def _responsible_name(item) -> str:
    if item.responsible_id is None:
        return str(_("Not provided"))
    return item.responsible.get_full_name() or item.responsible.username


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
