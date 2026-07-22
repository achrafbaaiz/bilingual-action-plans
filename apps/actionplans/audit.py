"""Append-only audit helpers for operational changes."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from django.utils.translation import gettext as _, gettext_lazy

from apps.actionplans.models import ActionItem, ActionPlan, AuditEvent


ACTION_SNAPSHOT_LABELS = {
    "category": gettext_lazy("Tracking category"),
    "objective": gettext_lazy("Objective"),
    "measure": gettext_lazy("Measure"),
    "measures": gettext_lazy("Measures and progress"),
    "responsible": gettext_lazy("Responsible"),
    "description": gettext_lazy("Description"),
    "forecast": gettext_lazy("Forecast"),
    "realization": gettext_lazy("Realization"),
    "objective_progress": gettext_lazy("Objective progress"),
    "measure_progress": gettext_lazy("Measure progress"),
    "deadline": gettext_lazy("Deadline"),
    "budget": gettext_lazy("Budget"),
    "observations": gettext_lazy("Observations"),
    "indicators": gettext_lazy("Key indicators"),
    "additional_fields": gettext_lazy("Additional fields"),
}


def _audit_value(value: Any) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, (date, datetime, Decimal)):
        return str(value)
    return str(value)


def action_item_snapshot(item: ActionItem) -> dict[str, Any]:
    responsible = ""
    if item.responsible_id:
        responsible = item.responsible.get_full_name() or item.responsible.username
    indicators = [
        {
            "label": indicator.label,
            "unit": indicator.unit,
            "target": _audit_value(indicator.target_value),
            "achieved": _audit_value(indicator.achieved_value),
        }
        for indicator in item.indicators.all()
    ]
    extra_fields = [
        {"label": field.label, "value": field.value, "order": field.order}
        for field in item.extra_fields.all()
    ]
    measures = [
        {
            "label": _("Measure %(order)s") % {"order": measure.order},
            "value": measure.description,
            "progress": _audit_value(measure.progress_rate),
        }
        for measure in item.measures.all()
    ]
    if not measures and item.measure.strip():
        measures = [
            {
                "label": _("Measure 1"),
                "value": item.measure,
                "progress": _audit_value(item.effective_measure_progress_rate),
            }
        ]
    return {
        "category": item.get_category_display(),
        "objective": item.objective,
        "measures": measures,
        "responsible": responsible,
        "description": item.description,
        "forecast": item.forecast,
        "realization": item.realization,
        "objective_progress": _audit_value(item.progress_rate),
        "deadline": _audit_value(item.deadline),
        "budget": _audit_value(item.budget_amount),
        "observations": item.observations,
        "indicators": indicators,
        "additional_fields": extra_fields,
    }


def action_item_changes(
    before: dict[str, Any] | None,
    after: dict[str, Any],
) -> dict[str, Any]:
    before = before or {}
    changed_fields = {
        name: {"before": before.get(name), "after": value}
        for name, value in after.items()
        if before.get(name) != value
    }
    return {
        "before": before,
        "after": after,
        "changed_fields": changed_fields,
    }


def audit_change_rows(event: AuditEvent) -> tuple[dict[str, str], ...]:
    rows = []
    for name, values in event.changes.get("changed_fields", {}).items():
        before = values.get("before")
        after = values.get("after")
        rows.append(
            {
                "label": str(ACTION_SNAPSHOT_LABELS.get(name, name)),
                "before": _display_audit_value(before),
                "after": _display_audit_value(after),
            }
        )
    return tuple(rows)


def _display_audit_value(value: Any) -> str:
    if value in (None, "", [], {}):
        return str(_("Not provided"))
    if isinstance(value, list):
        parts = []
        for entry in value:
            if isinstance(entry, dict):
                label = entry.get("label", "")
                content = entry.get("value")
                if content is None:
                    target = entry.get("target", "")
                    achieved = entry.get("achieved", "")
                    content = f"{achieved} / {target}".strip(" / ")
                progress = entry.get("progress")
                if progress not in (None, ""):
                    content = _("%(content)s (%(progress)s%%)") % {
                        "content": content,
                        "progress": progress,
                    }
                parts.append(f"{label}: {content}".strip(": "))
            else:
                parts.append(str(entry))
        return "; ".join(parts)
    return str(value)


def record_audit_event(
    *,
    actor,
    event_type: str,
    description: str,
    plan: ActionPlan | None = None,
    item: ActionItem | None = None,
    changes: dict[str, Any] | None = None,
) -> AuditEvent:
    if item is not None:
        plan = item.action_plan
    if plan is None:
        raise ValueError("An action plan or action item is required")
    return AuditEvent.objects.create(
        actor=actor,
        department=plan.department,
        action_plan=plan,
        action_item=item,
        event_type=event_type,
        description=description,
        changes=changes or {},
    )
