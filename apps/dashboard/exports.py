"""Dashboard export helpers."""

import csv
from datetime import datetime
from decimal import Decimal
from io import StringIO

from django.utils import timezone

from apps.actionplans.models import PlanYear
from apps.dashboard.metrics import (
    actions_by_status,
    completion_by_department,
    completion_by_year,
    late_or_blocked_actions,
)

DASHBOARD_SUMMARY_COLUMNS = (
    "section",
    "department",
    "calendar_year",
    "plan_type",
    "status",
    "action_id",
    "reason",
    "action_count",
    "plan_count",
    "average_completion",
    "deadline",
    "progress_rate",
    "measure_progress_rate",
    "objective",
)


def dashboard_summary_csv(
    *,
    plan_year: PlanYear,
    actor,
    generated_at: datetime | None = None,
) -> str:
    if generated_at is None:
        generated_at = timezone.now()

    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=DASHBOARD_SUMMARY_COLUMNS)
    writer.writeheader()
    writer.writerow(
        _row(
            section="summary",
            calendar_year=plan_year.current_year,
            objective=f"generated_at={generated_at.isoformat()}",
        )
    )

    for metric in completion_by_department(plan_year=plan_year, actor=actor):
        writer.writerow(
            _row(
                section="department_completion",
                department=metric.department.code,
                action_count=metric.action_count,
                average_completion=metric.average_completion,
                objective=metric.department.name_fr,
            )
        )

    for metric in completion_by_year(plan_year=plan_year, actor=actor):
        writer.writerow(
            _row(
                section="year_completion",
                calendar_year=metric.calendar_year,
                plan_type=metric.plan_type,
                action_count=metric.action_count,
                average_completion=metric.average_completion,
            )
        )

    for metric in actions_by_status(plan_year=plan_year, actor=actor):
        writer.writerow(
            _row(
                section="status",
                status=metric.status,
                action_count=metric.action_count,
                plan_count=metric.plan_count,
            )
        )

    for metric in late_or_blocked_actions(plan_year=plan_year, actor=actor):
        item = metric.action_item
        writer.writerow(
            _row(
                section="late_or_blocked",
                department=metric.department.code,
                calendar_year=item.action_plan.expected_calendar_year,
                plan_type=item.action_plan.plan_type,
                action_id=item.pk,
                reason=metric.reason,
                deadline=item.deadline.isoformat() if item.deadline else "",
                progress_rate=item.progress_rate,
                measure_progress_rate=item.effective_measure_progress_rate,
                objective=item.objective,
            )
        )

    return output.getvalue()


def _row(**values) -> dict[str, str]:
    row = {column: "" for column in DASHBOARD_SUMMARY_COLUMNS}
    for key, value in values.items():
        if isinstance(value, Decimal):
            row[key] = _format_decimal(value)
        else:
            row[key] = str(value)
    return row


def _format_decimal(value: Decimal) -> str:
    return format(value.normalize(), "f")
