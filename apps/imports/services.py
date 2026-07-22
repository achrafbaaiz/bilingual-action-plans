"""Persistence services for parsed workbook rows."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.actionplans.models import (
    ActionItem,
    ActionMeasure,
    ActionPlan,
    Indicator,
    PlanYear,
)
from apps.actionplans.audit import (
    action_item_changes,
    action_item_snapshot,
    record_audit_event,
)
from apps.actionplans.models import AuditEvent
from apps.departments.models import Department
from apps.imports.parser import ParsedSheet
from apps.imports.validation import validate_sheet


@dataclass(frozen=True)
class ImportResult:
    action_plan: ActionPlan | None
    created_items: int
    dry_run: bool


def import_parsed_sheet(
    *,
    parsed_sheet: ParsedSheet,
    plan_year: PlanYear,
    department: Department,
    dry_run: bool = False,
    actor=None,
) -> ImportResult:
    validation_report = validate_sheet(parsed_sheet)
    if not validation_report.is_valid:
        raise ValidationError(
            {
                "rows": [
                    f"{error.row_number}:{error.field}:{error.message}"
                    for error in validation_report.errors
                ]
            }
        )

    with transaction.atomic():
        action_plan, _created = ActionPlan.objects.get_or_create(
            plan_year=plan_year,
            department=department,
            plan_type=parsed_sheet.plan_type,
        )
        if action_plan.status not in {
            ActionPlan.Status.DRAFT,
            ActionPlan.Status.RETURNED,
        }:
            raise ValidationError(
                {"plan": "Excel rows can only be imported into draft or returned plans."}
            )
        created_items = 0
        start_order = action_plan.items.count() + 1
        for order, rows in enumerate(_group_rows_by_objective(parsed_sheet.rows), start=start_order):
            row = rows[0]
            measure_rows = [entry for entry in rows if entry.measure.strip()]
            measure_progress = [
                _measure_progress(entry, parsed_sheet.plan_type)
                for entry in measure_rows
            ]
            recorded_progress = [value for value in measure_progress if value is not None]
            average_progress = (
                sum(recorded_progress, Decimal("0")) / Decimal(len(recorded_progress))
                if recorded_progress
                else None
            )
            item = ActionItem.objects.create(
                action_plan=action_plan,
                order=order,
                objective=row.objective,
                measure="\n".join(entry.measure for entry in measure_rows),
                description=_joined_values(rows, "description"),
                forecast=_joined_values(rows, "forecast"),
                realization=_joined_values(rows, "realization"),
                progress_rate=average_progress,
                measure_progress_rate=average_progress,
                observations=_joined_values(rows, "observations"),
                deadline=next((entry.deadline for entry in rows if entry.deadline), None),
                source_row_number=row.source_row_number,
            )
            ActionMeasure.objects.bulk_create(
                [
                    ActionMeasure(
                        action_item=item,
                        order=measure_order,
                        description=entry.measure,
                        progress_rate=measure_progress[measure_order - 1],
                    )
                    for measure_order, entry in enumerate(measure_rows, start=1)
                ]
            )
            created_items += 1
            for entry in rows:
                if entry.indicator is not None:
                    Indicator.objects.create(
                        action_item=item,
                        label=entry.indicator.label,
                        unit=entry.indicator.unit,
                        target_value=entry.indicator.target_value,
                    )
            if actor is not None:
                record_audit_event(
                    actor=actor,
                    event_type=AuditEvent.EventType.CREATED,
                    description=f"Action {item} was imported from Excel.",
                    item=item,
                    changes={
                        **action_item_changes(None, action_item_snapshot(item)),
                        "source_row": row.source_row_number,
                    },
                )
        if dry_run:
            transaction.set_rollback(True)
            return ImportResult(
                action_plan=None,
                created_items=created_items,
                dry_run=True,
            )
    return ImportResult(
        action_plan=action_plan,
        created_items=created_items,
        dry_run=False,
    )


def _group_rows_by_objective(rows):
    groups = []
    for row in rows:
        if groups and groups[-1][0].objective == row.objective:
            groups[-1].append(row)
        else:
            groups.append([row])
    return groups


def _joined_values(rows, field_name: str) -> str:
    values = []
    for row in rows:
        value = str(getattr(row, field_name) or "").strip()
        if value and value not in values:
            values.append(value)
    return "\n".join(values)


def _measure_progress(row, plan_type: str):
    if row.progress_rate is not None:
        return row.progress_rate
    if plan_type == ActionPlan.PlanType.PROJECT:
        return Decimal("0")
    if plan_type != ActionPlan.PlanType.BILAN:
        return None
    try:
        forecast = Decimal(str(row.forecast).strip())
        realization = Decimal(str(row.realization).strip())
    except (InvalidOperation, ValueError):
        return None
    if forecast <= 0:
        return None
    return realization / forecast * Decimal("100")
