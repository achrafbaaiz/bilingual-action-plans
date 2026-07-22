"""Validation for parsed workbook rows."""

from dataclasses import dataclass
from decimal import Decimal

from django.utils.translation import gettext_lazy as _

from apps.actionplans.models import ActionPlan
from apps.imports.parser import ImportedActionRow, ParsedSheet


@dataclass(frozen=True)
class ImportRowError:
    row_number: int
    field: str
    message: str


@dataclass(frozen=True)
class ImportValidationReport:
    errors: tuple[ImportRowError, ...]

    @property
    def is_valid(self) -> bool:
        return not self.errors


def validate_sheet(parsed_sheet: ParsedSheet) -> ImportValidationReport:
    errors = []
    for row in parsed_sheet.rows:
        errors.extend(validate_row(row))
    return ImportValidationReport(errors=tuple(errors))


def validate_row(row: ImportedActionRow) -> tuple[ImportRowError, ...]:
    errors = []
    require_text(errors, row, "objective", row.objective, _("Objective is required."))
    require_text(errors, row, "measure", row.measure, _("Measure is required."))

    if row.plan_type == ActionPlan.PlanType.BILAN:
        require_text(
            errors,
            row,
            "realization",
            row.realization,
            _("Realization is required for bilan rows."),
        )

    if row.plan_type == ActionPlan.PlanType.ADVANCEMENT:
        if row.progress_rate is None:
            errors.append(
                ImportRowError(
                    row.source_row_number,
                    "progress_rate",
                    str(_("Progress rate is required for advancement rows.")),
                )
            )
        elif row.progress_rate < Decimal("0") or row.progress_rate > Decimal("999.99"):
            errors.append(
                ImportRowError(
                    row.source_row_number,
                    "progress_rate",
                    str(_("Progress rate must be between 0 and 999.99.")),
                )
            )

    if row.plan_type == ActionPlan.PlanType.PROJECT:
        require_text(
            errors,
            row,
            "forecast",
            row.forecast,
            _("Forecast is required for project rows."),
        )
        if row.indicator is None or not row.indicator.label.strip():
            errors.append(
                ImportRowError(
                    row.source_row_number,
                    "indicator",
                    str(_("Indicator is required for project rows.")),
                )
            )

    return tuple(errors)


def require_text(
    errors: list[ImportRowError],
    row: ImportedActionRow,
    field: str,
    value: str,
    message,
) -> None:
    if not value.strip():
        errors.append(ImportRowError(row.source_row_number, field, str(message)))
