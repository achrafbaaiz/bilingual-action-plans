"""Approval requests and in-app notifications."""

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts.models import User
from apps.accounts.permissions import Capability, user_has_capability
from apps.actionplans.audit import record_audit_event
from apps.actionplans.models import (
    ActionItem,
    ApprovalRequest,
    AuditEvent,
    Notification,
)
from apps.departments.models import Department
from apps.departments.permissions import user_can_access_department


def can_review_institutional_approvals(actor) -> bool:
    if not getattr(actor, "is_authenticated", False):
        return False
    if getattr(actor, "is_superuser", False) or actor.role == User.Role.ADMIN:
        return True
    return bool(
        actor.role == User.Role.DIRECTION_MANAGER
        and actor.department
        and actor.department.code == Department.Code.GENERAL_SECRETARIAT
    )


def approval_reviewers():
    user_model = get_user_model()
    return user_model.objects.filter(is_active=True).filter(
        Q(is_superuser=True)
        | Q(role=User.Role.ADMIN)
        | Q(
            role=User.Role.DIRECTION_MANAGER,
            department__code=Department.Code.GENERAL_SECRETARIAT,
        )
    )


def request_item_approval(
    item: ActionItem,
    *,
    actor,
    reason: str,
) -> ApprovalRequest:
    if item.action_plan.plan_year.closed or not item.action_plan.plan_year.active:
        raise ValidationError(
            {"plan_year": _("Closed or inactive planning cycles are read-only.")}
        )
    if not user_can_access_department(actor, item.action_plan.department):
        raise PermissionDenied(_("You cannot request approval for this action."))
    if not user_has_capability(actor, Capability.CONTRIBUTE_ACTION_ITEMS):
        raise PermissionDenied(_("You cannot request approvals."))
    if not reason.strip():
        raise ValidationError({"reason": _("An approval reason is required.")})
    if item.approval_requests.filter(status=ApprovalRequest.Status.PENDING).exists():
        raise ValidationError(
            {"reason": _("This action already has a pending approval request.")}
        )

    with transaction.atomic():
        approval = ApprovalRequest.objects.create(
            action_item=item,
            requested_by=actor,
            reason=reason.strip(),
        )
        link = reverse("actionplans:approval-detail", args=[approval.pk])
        Notification.objects.bulk_create(
            [
                Notification(
                    recipient=reviewer,
                    title=_("New approval request"),
                    body=_("%(user)s requested approval for %(action)s.")
                    % {"user": actor.get_full_name() or actor.username, "action": item},
                    link=link,
                )
                for reviewer in approval_reviewers().exclude(pk=actor.pk)
            ]
        )
        record_audit_event(
            actor=actor,
            event_type=AuditEvent.EventType.APPROVAL_REQUESTED,
            description=_("Approval requested for action %(action)s.")
            % {"action": item},
            item=item,
            changes={"reason": reason.strip()},
        )
    return approval


def cancel_item_approval(
    approval: ApprovalRequest,
    *,
    actor,
) -> ApprovalRequest:
    with transaction.atomic():
        approval = (
            ApprovalRequest.objects.select_for_update()
            .select_related("action_item__action_plan__department", "requested_by")
            .get(pk=approval.pk)
        )
        if approval.requested_by_id != actor.pk or not user_can_access_department(
            actor,
            approval.action_item.action_plan.department,
        ):
            raise PermissionDenied(_("You cannot cancel this approval request."))
        if approval.status != ApprovalRequest.Status.PENDING:
            raise ValidationError(
                {"status": _("Only pending approval requests can be cancelled.")}
            )

        approval.status = ApprovalRequest.Status.CANCELLED
        approval.save(update_fields=["status", "updated_at"])

        link = reverse("actionplans:approval-detail", args=[approval.pk])
        reviewers = approval_reviewers().exclude(pk=actor.pk)
        Notification.objects.filter(
            recipient__in=reviewers,
            link=link,
            read_at__isnull=True,
        ).update(read_at=timezone.now())
        Notification.objects.bulk_create(
            [
                Notification(
                    recipient=reviewer,
                    title=_("Approval request cancelled"),
                    body=_("%(user)s cancelled the approval request for %(action)s.")
                    % {
                        "user": actor.get_full_name() or actor.username,
                        "action": approval.action_item,
                    },
                    link=link,
                )
                for reviewer in reviewers
            ]
        )
        record_audit_event(
            actor=actor,
            event_type=AuditEvent.EventType.APPROVAL_CANCELLED,
            description=_("Approval request cancelled for action %(action)s.")
            % {"action": approval.action_item},
            item=approval.action_item,
            changes={"status": ApprovalRequest.Status.CANCELLED},
        )
    return approval


def review_item_approval(
    approval: ApprovalRequest,
    *,
    actor,
    decision: str,
    comment: str = "",
) -> ApprovalRequest:
    if not can_review_institutional_approvals(actor):
        raise PermissionDenied(_("You cannot review institutional approvals."))
    if decision not in {"approve", "reject"}:
        raise ValidationError({"decision": _("Select a valid review decision.")})
    if decision == "reject" and not comment.strip():
        raise ValidationError(
            {"comment": _("A comment is required when rejecting a request.")}
        )

    status = (
        ApprovalRequest.Status.APPROVED
        if decision == "approve"
        else ApprovalRequest.Status.REJECTED
    )
    event_type = (
        AuditEvent.EventType.APPROVED
        if decision == "approve"
        else AuditEvent.EventType.REJECTED
    )
    with transaction.atomic():
        approval = (
            ApprovalRequest.objects.select_for_update()
            .select_related("action_item__action_plan__department", "requested_by")
            .get(pk=approval.pk)
        )
        if approval.status != ApprovalRequest.Status.PENDING:
            raise ValidationError(
                {"status": _("Only pending approval requests can be reviewed.")}
            )
        approval.status = status
        approval.reviewed_by = actor
        approval.review_comment = comment.strip()
        approval.reviewed_at = timezone.now()
        approval.save(
            update_fields=[
                "status",
                "reviewed_by",
                "review_comment",
                "reviewed_at",
                "updated_at",
            ]
        )
        Notification.objects.create(
            recipient=approval.requested_by,
            title=_("Approval request reviewed"),
            body=_("Your request for %(action)s was %(status)s.")
            % {
                "action": approval.action_item,
                "status": approval.get_status_display().lower(),
            },
            link=reverse(
                "actionplans:action-detail",
                args=[approval.action_item_id],
            ),
        )
        record_audit_event(
            actor=actor,
            event_type=event_type,
            description=_("Approval request for action %(action)s was %(status)s.")
            % {
                "action": approval.action_item,
                "status": approval.get_status_display().lower(),
            },
            item=approval.action_item,
            changes={"comment": comment.strip(), "status": status},
        )
    return approval
