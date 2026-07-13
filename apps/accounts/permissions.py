from enum import StrEnum
from typing import Any


class Capability(StrEnum):
    MANAGE_ALL_DEPARTMENTS = "manage_all_departments"
    MANAGE_USERS = "manage_users"
    MANAGE_ACTION_PLANS = "manage_action_plans"
    RUN_IMPORTS = "run_imports"
    VIEW_REPORTS = "view_reports"
    MANAGE_ASSIGNED_DEPARTMENT = "manage_assigned_department"
    CONTRIBUTE_ACTION_ITEMS = "contribute_action_items"
    VIEW_ASSIGNED_DEPARTMENT = "view_assigned_department"
    REVIEW_ASSIGNED_PLANS = "review_assigned_plans"


ADMIN_CAPABILITIES = frozenset(
    {
        Capability.MANAGE_ALL_DEPARTMENTS,
        Capability.MANAGE_USERS,
        Capability.MANAGE_ACTION_PLANS,
        Capability.RUN_IMPORTS,
        Capability.VIEW_REPORTS,
    },
)

DIRECTION_MANAGER_CAPABILITIES = frozenset(
    {
        Capability.MANAGE_ASSIGNED_DEPARTMENT,
        Capability.CONTRIBUTE_ACTION_ITEMS,
        Capability.VIEW_ASSIGNED_DEPARTMENT,
        Capability.REVIEW_ASSIGNED_PLANS,
        Capability.VIEW_REPORTS,
    },
)

CONTRIBUTOR_CAPABILITIES = frozenset(
    {
        Capability.CONTRIBUTE_ACTION_ITEMS,
        Capability.VIEW_ASSIGNED_DEPARTMENT,
    },
)

VIEWER_CAPABILITIES = frozenset({Capability.VIEW_ASSIGNED_DEPARTMENT})


ROLE_CAPABILITIES = {
    "ADMIN": ADMIN_CAPABILITIES,
    "DIRECTION_MANAGER": DIRECTION_MANAGER_CAPABILITIES,
    "CONTRIBUTOR": CONTRIBUTOR_CAPABILITIES,
    "VIEWER": VIEWER_CAPABILITIES,
}


def user_capabilities(user: Any) -> frozenset[Capability]:
    if not getattr(user, "is_authenticated", False):
        return frozenset()
    if getattr(user, "is_superuser", False):
        return frozenset(Capability)
    return ROLE_CAPABILITIES.get(getattr(user, "role", None), frozenset())


def user_has_capability(user: Any, capability: Capability) -> bool:
    return capability in user_capabilities(user)
