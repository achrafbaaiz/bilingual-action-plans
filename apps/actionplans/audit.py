"""Append-only audit helpers for operational changes."""

from typing import Any

from apps.actionplans.models import ActionItem, ActionPlan, AuditEvent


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
