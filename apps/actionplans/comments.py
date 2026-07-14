"""Review comment services for action plans."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.accounts.services import user_can_review_department_plans
from apps.actionplans.models import ActionPlan, ActionPlanComment
from apps.departments.permissions import user_can_access_department


def visible_comments_for_plan(plan: ActionPlan, *, actor):
    if not user_can_access_department(actor, plan.department):
        raise PermissionDenied(_("You cannot view comments for this plan."))
    return plan.comments.select_related("author")


def add_plan_comment(plan: ActionPlan, *, actor, body: str) -> ActionPlanComment:
    if not user_can_access_department(actor, plan.department):
        raise PermissionDenied(_("You cannot comment on this plan."))
    if not (
        user_has_capability(actor, Capability.CONTRIBUTE_ACTION_ITEMS)
        or user_can_review_department_plans(actor, plan.department)
    ):
        raise PermissionDenied(_("You cannot comment on action plans."))
    if not body.strip():
        raise ValidationError({"body": _("Comment text is required.")})

    return ActionPlanComment.objects.create(
        action_plan=plan,
        author=actor,
        body=body.strip(),
    )


def resolve_plan_comment(comment: ActionPlanComment, *, actor) -> ActionPlanComment:
    if not user_can_review_department_plans(actor, comment.action_plan.department):
        raise PermissionDenied(_("You cannot resolve this comment."))
    with transaction.atomic():
        comment.resolved = True
        comment.save(update_fields=["resolved", "updated_at"])
    return comment
