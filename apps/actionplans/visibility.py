"""Read visibility for the institution-wide commitment register."""

from typing import Any

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.actionplans.models import ActionItem, ActionPlan, AuditEvent
from apps.departments.permissions import scope_queryset_to_user


def user_can_view_all_actions(user: Any) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return getattr(user, "role", None) in {
        User.Role.ADMIN,
        User.Role.DIRECTION_MANAGER,
    }


def scope_action_items_to_user(
    queryset: QuerySet[ActionItem],
    user: Any,
) -> QuerySet[ActionItem]:
    if user_can_view_all_actions(user):
        return queryset
    return scope_queryset_to_user(
        queryset,
        user,
        department_field="action_plan__department",
    )


def scope_action_plans_to_user(
    queryset: QuerySet[ActionPlan],
    user: Any,
) -> QuerySet[ActionPlan]:
    if user_can_view_all_actions(user):
        return queryset
    return scope_queryset_to_user(queryset, user)


def scope_audit_events_to_user(
    queryset: QuerySet[AuditEvent],
    user: Any,
) -> QuerySet[AuditEvent]:
    if user_can_view_all_actions(user):
        return queryset
    return scope_queryset_to_user(queryset, user)
