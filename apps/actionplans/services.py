from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.accounts.services import user_can_review_department_plans
from apps.actionplans.audit import record_audit_event
from apps.actionplans.approvals import approval_reviewers
from apps.actionplans.models import ActionPlan, AuditEvent, Notification
from apps.departments.permissions import user_can_access_department


ALLOWED_TRANSITIONS = {
    ActionPlan.Status.DRAFT: {
        ActionPlan.Status.SUBMITTED,
    },
    ActionPlan.Status.RETURNED: {
        ActionPlan.Status.SUBMITTED,
    },
    ActionPlan.Status.SUBMITTED: {
        ActionPlan.Status.VALIDATED,
        ActionPlan.Status.RETURNED,
    },
    ActionPlan.Status.VALIDATED: {
        ActionPlan.Status.ARCHIVED,
    },
    ActionPlan.Status.ARCHIVED: set(),
}

def _ensure_transition(plan: ActionPlan, target_status: str) -> None:
    allowed_targets = ALLOWED_TRANSITIONS.get(plan.status, set())
    if target_status not in allowed_targets:
        raise ValidationError(
            {
                "status": _(
                    "Transition from %(source)s to %(target)s is not allowed.",
                )
                % {
                    "source": plan.status,
                    "target": target_status,
                },
            },
        )


def _ensure_department_actor(actor, plan: ActionPlan) -> None:
    if user_has_capability(actor, Capability.MANAGE_ACTION_PLANS):
        return
    if not user_can_access_department(actor, plan.department):
        raise PermissionDenied(
            _("You cannot act on a plan outside your department."),
        )


def submit_plan(plan: ActionPlan, *, actor) -> ActionPlan:
    if plan.plan_year.closed or not plan.plan_year.active:
        raise ValidationError(
            {"plan_year": _("Closed or inactive planning cycles are read-only.")}
        )
    _ensure_transition(plan, ActionPlan.Status.SUBMITTED)
    _ensure_department_actor(actor, plan)
    if not user_has_capability(actor, Capability.CONTRIBUTE_ACTION_ITEMS):
        raise PermissionDenied(_("You cannot submit action plans."))
    plan.validate_ready_for_submission()

    with transaction.atomic():
        plan.status = ActionPlan.Status.SUBMITTED
        plan.submitted_by = actor
        plan.submitted_at = timezone.now()
        plan.return_reason = ""
        plan.save(
            update_fields=[
                "status",
                "submitted_by",
                "submitted_at",
                "return_reason",
                "updated_at",
            ],
        )
        record_audit_event(
            actor=actor,
            event_type=AuditEvent.EventType.SUBMITTED,
            description=_("Action plan %(plan)s was submitted.") % {"plan": plan},
            plan=plan,
        )
        Notification.objects.bulk_create(
            [
                Notification(
                    recipient=reviewer,
                    title=_("Action plan submitted"),
                    body=_("%(user)s submitted %(plan)s for validation.")
                    % {"user": actor.get_full_name() or actor.username, "plan": plan},
                    link=reverse("actionplans:plan-review", args=[plan.pk]),
                )
                for reviewer in approval_reviewers().exclude(pk=actor.pk)
            ]
        )
    return plan


def validate_plan(plan: ActionPlan, *, actor) -> ActionPlan:
    _ensure_transition(plan, ActionPlan.Status.VALIDATED)
    if not user_can_review_department_plans(actor, plan.department):
        raise PermissionDenied(_("You cannot validate this action plan."))

    with transaction.atomic():
        plan.status = ActionPlan.Status.VALIDATED
        plan.validated_by = actor
        plan.validated_at = timezone.now()
        plan.return_reason = ""
        plan.save(
            update_fields=[
                "status",
                "validated_by",
                "validated_at",
                "return_reason",
                "updated_at",
            ],
        )
        record_audit_event(
            actor=actor,
            event_type=AuditEvent.EventType.VALIDATED,
            description=_("Action plan %(plan)s was validated.") % {"plan": plan},
            plan=plan,
        )
        if plan.submitted_by_id and plan.submitted_by_id != actor.pk:
            Notification.objects.create(
                recipient=plan.submitted_by,
                title=_("Action plan validated"),
                body=_("%(plan)s was validated.") % {"plan": plan},
                link=(
                    f"{reverse('actionplans:action-list')}?cycle={plan.plan_year_id}"
                    f"&period={plan.plan_type}"
                ),
            )
    return plan


def return_plan(plan: ActionPlan, *, actor, reason: str) -> ActionPlan:
    _ensure_transition(plan, ActionPlan.Status.RETURNED)
    if not user_can_review_department_plans(actor, plan.department):
        raise PermissionDenied(_("You cannot return this action plan."))
    if not reason.strip():
        raise ValidationError({"return_reason": _("A return reason is required.")})

    with transaction.atomic():
        plan.status = ActionPlan.Status.RETURNED
        plan.return_reason = reason.strip()
        plan.save(
            update_fields=[
                "status",
                "return_reason",
                "updated_at",
            ],
        )
        record_audit_event(
            actor=actor,
            event_type=AuditEvent.EventType.RETURNED,
            description=_("Action plan %(plan)s was returned.") % {"plan": plan},
            plan=plan,
            changes={"reason": reason.strip()},
        )
        if plan.submitted_by_id and plan.submitted_by_id != actor.pk:
            Notification.objects.create(
                recipient=plan.submitted_by,
                title=_("Action plan returned"),
                body=_("%(plan)s was returned for correction.") % {"plan": plan},
                link=(
                    f"{reverse('actionplans:action-list')}?cycle={plan.plan_year_id}"
                    f"&period={plan.plan_type}"
                ),
            )
    return plan


def archive_plan(plan: ActionPlan, *, actor) -> ActionPlan:
    _ensure_transition(plan, ActionPlan.Status.ARCHIVED)
    if not user_has_capability(actor, Capability.MANAGE_ACTION_PLANS):
        raise PermissionDenied(_("You cannot archive action plans."))

    with transaction.atomic():
        plan.status = ActionPlan.Status.ARCHIVED
        plan.save(update_fields=["status", "updated_at"])
    return plan


WORKFLOW_ACTIONS = {
    "submit": submit_plan,
    "validate": validate_plan,
    "return": return_plan,
    "archive": archive_plan,
}


def apply_workflow_action(
    plan: ActionPlan,
    *,
    action: str,
    actor,
    reason: str = "",
) -> ActionPlan:
    try:
        handler = WORKFLOW_ACTIONS[action]
    except KeyError as exc:
        raise ValidationError({"action": _("Unsupported workflow action.")}) from exc

    if action == "return":
        return handler(plan, actor=actor, reason=reason)
    return handler(plan, actor=actor)
