"""Persistence services for parsed workbook rows."""

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.actionplans.models import ActionItem, ActionPlan, Indicator, PlanYear
from apps.actionplans.audit import record_audit_event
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
        for order, row in enumerate(parsed_sheet.rows, start=start_order):
            item = ActionItem.objects.create(
                action_plan=action_plan,
                order=order,
                objective=row.objective,
                measure=row.measure,
                forecast=row.forecast,
                realization=row.realization,
                progress_rate=row.progress_rate,
                observations=row.observations,
                deadline=row.deadline,
                source_row_number=row.source_row_number,
            )
            created_items += 1
            if row.indicator is not None:
                Indicator.objects.create(
                    action_item=item,
                    label=row.indicator.label,
                    unit=row.indicator.unit,
                    target_value=row.indicator.target_value,
                )
            if actor is not None:
                record_audit_event(
                    actor=actor,
                    event_type=AuditEvent.EventType.CREATED,
                    description=f"Action {item} was imported from Excel.",
                    item=item,
                    changes={"source_row": row.source_row_number},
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
