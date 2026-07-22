"""Workbook parsing into structured import rows."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from apps.imports.mapping import (
    SheetMapping,
    get_sheet_mapping,
    header_target,
    normalized_header,
)


@dataclass(frozen=True)
class ImportedIndicator:
    label: str = ""
    unit: str = ""
    target_value: Decimal | None = None


@dataclass(frozen=True)
class ImportedActionRow:
    source_row_number: int
    plan_type: str
    objective: str = ""
    measure: str = ""
    description: str = ""
    forecast: str = ""
    realization: str = ""
    progress_rate: Decimal | None = None
    observations: str = ""
    deadline: date | None = None
    indicator: ImportedIndicator | None = None


@dataclass(frozen=True)
class ParsedSheet:
    language: str
    sheet_name: str
    plan_type: str
    rows: tuple[ImportedActionRow, ...]


class MissingWorkbookHeaderError(ValueError):
    pass


def parse_sheet(path: Path | str, language: str, sheet_name: str) -> ParsedSheet:
    mapping = get_sheet_mapping(language, sheet_name)
    workbook = load_workbook(path, data_only=False)
    sheet = resolve_worksheet(workbook, mapping)
    header_row, header_indexes = read_header_indexes(sheet, mapping)
    first_data_row = data_start_row(sheet, header_row, header_indexes)
    rows = []
    last_objective = ""

    for row_number in range(first_data_row, sheet.max_row + 1):
        row_values = {
            column.target: mapped_cell_value(
                sheet,
                row_number,
                header_indexes[column.target],
                column.target,
            )
            for column in mapping.columns
            if column.target in header_indexes
        }
        for column in mapping.columns:
            row_values.setdefault(column.target, None)
        if is_ignored_row(row_values):
            continue
        if not row_values["objective"] and row_values["measure"] and last_objective:
            row_values["objective"] = last_objective
        if not any(row_values.values()):
            continue
        if row_values["objective"]:
            last_objective = text_value(row_values["objective"])
        rows.append(build_imported_row(mapping, row_number, row_values))

    return ParsedSheet(
        language=language,
        sheet_name=sheet.title,
        plan_type=mapping.plan_type,
        rows=tuple(rows),
    )


def read_header_indexes(sheet, mapping: SheetMapping) -> tuple[int, dict[str, int]]:
    required_targets = {
        column.target
        for column in mapping.columns
        if mapping.plan_type in column.required_for
    }
    best_row = mapping.header_row
    best_indexes = {}
    for row_number in range(1, min(sheet.max_row, 20) + 1):
        indexes = {}
        for cell in sheet[row_number]:
            target = header_target(mapping.language, cell.value)
            if target is not None and target not in indexes:
                indexes[target] = cell.column
        if len(indexes) > len(best_indexes):
            best_row = row_number
            best_indexes = indexes
        if required_targets.issubset(indexes):
            return row_number, indexes

    missing_targets = required_targets - set(best_indexes)
    missing_headers = [
        column.header
        for column in mapping.columns
        if column.target in missing_targets
    ]
    raise MissingWorkbookHeaderError(
        f"Missing required headers on {sheet.title}: "
        + ", ".join(missing_headers)
    )


def resolve_worksheet(workbook, mapping: SheetMapping):
    if mapping.sheet_name in workbook.sheetnames:
        return workbook[mapping.sheet_name]
    prefixes = {
        "fr": {
            "BILAN": ("bilan",),
            "ADVANCEMENT": ("avancement",),
            "PROJECT": ("projet", "programme d'action"),
        },
        "ar": {
            "BILAN": ("حصيلة",),
            "ADVANCEMENT": ("تتبع",),
            "PROJECT": ("مشروع",),
        },
    }
    expected_prefixes = prefixes[mapping.language][mapping.plan_type]
    matches = [
        title
        for title in workbook.sheetnames
        if normalized_header(title).startswith(expected_prefixes)
    ]
    if len(matches) == 1:
        return workbook[matches[0]]
    raise KeyError(
        f"Worksheet {mapping.sheet_name!r} was not found and could not be detected."
    )


def data_start_row(sheet, header_row: int, header_indexes: dict[str, int]) -> int:
    last_header_row = header_row
    header_coordinates = {
        sheet.cell(row=header_row, column=column).coordinate
        for column in header_indexes.values()
    }
    for merged_range in sheet.merged_cells.ranges:
        if any(coordinate in merged_range for coordinate in header_coordinates):
            last_header_row = max(last_header_row, merged_range.max_row)
    return last_header_row + 1


def build_imported_row(
    mapping: SheetMapping,
    row_number: int,
    row_values: dict[str, Any],
) -> ImportedActionRow:
    indicator_label = text_value(row_values["indicator.label"])
    indicator = None
    if indicator_label:
        indicator = ImportedIndicator(
            label=indicator_label,
            unit=text_value(row_values["indicator.unit"]),
            target_value=decimal_value(row_values["indicator.target_value"]),
        )

    return ImportedActionRow(
        source_row_number=row_number,
        plan_type=mapping.plan_type,
        objective=text_value(row_values["objective"]),
        measure=text_value(row_values["measure"]),
        description=text_value(row_values["description"]),
        forecast=text_value(row_values["forecast"]),
        realization=text_value(row_values["realization"]),
        progress_rate=percentage_value(row_values["progress_rate"]),
        observations=text_value(row_values["observations"]),
        deadline=date_value(row_values["deadline"]),
        indicator=indicator,
    )


def merged_cell_value(sheet, row_number: int, column_number: int):
    return merged_cell(sheet, row_number, column_number).value


def merged_cell(sheet, row_number: int, column_number: int):
    cell = sheet.cell(row=row_number, column=column_number)
    if cell.value is not None:
        return cell

    for merged_range in sheet.merged_cells.ranges:
        if cell.coordinate in merged_range:
            return sheet.cell(
                row=merged_range.min_row,
                column=merged_range.min_col,
            )
    return cell


def mapped_cell_value(sheet, row_number: int, column_number: int, target: str):
    cell = merged_cell(sheet, row_number, column_number)
    value = normalize_cell(cell.value)
    if target == "progress_rate":
        return percentage_value(value, number_format=cell.number_format)
    return value


def normalize_cell(value):
    if isinstance(value, str):
        return value.strip()
    return value


def text_value(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def decimal_value(value) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value).strip())
    except InvalidOperation:
        return None


def percentage_value(value, *, number_format: str = "") -> Decimal | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float, Decimal)):
        decimal = Decimal(str(value))
        if "%" in number_format:
            return decimal * 100
        return decimal * 100 if decimal <= 1 else decimal
    text = str(value).strip().replace("%", "")
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def date_value(value) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        return None


def is_ignored_row(row_values: dict[str, Any]) -> bool:
    objective = text_value(row_values["objective"]).lower()
    measure = text_value(row_values["measure"]).lower()
    return objective.startswith("total") or measure.startswith("total")
