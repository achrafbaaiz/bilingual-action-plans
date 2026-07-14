"""Administration review workflow helpers."""

from django.core.exceptions import PermissionDenied
from django.utils.translation import gettext_lazy as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.actionplans.models import ActionPlan
from apps.actionplans.services import apply_workflow_action


def submitted_plans_for_admin_review(*, actor):
    if not user_has_capability(actor, Capability.MANAGE_ACTION_PLANS):
        raise PermissionDenied(_("You cannot review all submitted plans."))
    return ActionPlan.objects.filter(
        status=ActionPlan.Status.SUBMITTED,
    ).select_related("department", "plan_year", "submitted_by")


def record_admin_review_decision(
    plan: ActionPlan,
    *,
    actor,
    decision: str,
    reason: str = "",
) -> ActionPlan:
    if not user_has_capability(actor, Capability.MANAGE_ACTION_PLANS):
        raise PermissionDenied(_("You cannot record administration decisions."))
    if decision not in {"validate", "return"}:
        raise ValueError("decision must be 'validate' or 'return'")
    return apply_workflow_action(plan, action=decision, actor=actor, reason=reason)
