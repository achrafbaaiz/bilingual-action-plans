from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.accounts.services import user_can_review_department_plans
from apps.actionplans.approvals import (
    can_review_institutional_approvals,
    request_item_approval,
    review_item_approval,
)
from apps.actionplans.audit import record_audit_event
from apps.actionplans.forms import (
    ActionRecordForm,
    ApprovalRequestForm,
    ApprovalReviewForm,
    PlanReviewForm,
)
from apps.actionplans.models import (
    ActionItem,
    ActionPlan,
    ApprovalRequest,
    AuditEvent,
    Notification,
    PlanYear,
)
from apps.actionplans.services import return_plan, submit_plan, validate_plan
from apps.departments.permissions import scope_queryset_to_user


def _scoped_items(actor):
    return scope_queryset_to_user(
        ActionItem.objects.select_related(
            "action_plan__department",
            "action_plan__plan_year",
            "responsible",
        ),
        actor,
        department_field="action_plan__department",
    )


def _validation_message(exc: ValidationError) -> str:
    if hasattr(exc, "message_dict"):
        return " ".join(
            str(message)
            for field_messages in exc.message_dict.values()
            for message in field_messages
        )
    return " ".join(str(message) for message in exc.messages)


@login_required
def action_list(request):
    items = _scoped_items(request.user)
    selected_year = request.GET.get("year", "")
    selected_status = request.GET.get("status", "")
    query = request.GET.get("q", "").strip()
    if selected_year:
        items = items.filter(action_plan__plan_year_id=selected_year)
    if selected_status:
        items = items.filter(action_plan__status=selected_status)
    if query:
        items = items.filter(
            Q(objective__icontains=query)
            | Q(measure__icontains=query)
            | Q(responsible__username__icontains=query)
        )
    return render(
        request,
        "actionplans/action_list.html",
        {
            "items": items,
            "plan_years": PlanYear.objects.all(),
            "statuses": ActionPlan.Status.choices,
            "selected_year": selected_year,
            "selected_status": selected_status,
            "query": query,
            "can_create": request.user.is_superuser
            or user_has_capability(request.user, Capability.CONTRIBUTE_ACTION_ITEMS),
        },
    )


@login_required
def action_detail(request, pk: int):
    item = get_object_or_404(
        _scoped_items(request.user).prefetch_related(
            "indicators", "approval_requests__requested_by", "audit_events__actor"
        ),
        pk=pk,
    )
    can_edit = (
        item.action_plan.status
        in {ActionPlan.Status.DRAFT, ActionPlan.Status.RETURNED}
        and (
            request.user.is_superuser
            or (
                user_has_capability(
                    request.user,
                    Capability.CONTRIBUTE_ACTION_ITEMS,
                )
                and request.user.department_id == item.action_plan.department_id
            )
        )
    )
    can_submit = can_edit and item.action_plan.items.exists()
    return render(
        request,
        "actionplans/action_detail.html",
        {
            "item": item,
            "can_edit": can_edit,
            "can_submit": can_submit,
            "approval_form": ApprovalRequestForm(),
        },
    )


@login_required
def action_create(request):
    if not (
        request.user.is_superuser
        or user_has_capability(request.user, Capability.CONTRIBUTE_ACTION_ITEMS)
    ):
        raise PermissionDenied
    form = ActionRecordForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            item = form.save_record()
        except ValidationError as exc:
            form.add_error(None, _validation_message(exc))
        else:
            record_audit_event(
                actor=request.user,
                event_type=AuditEvent.EventType.CREATED,
                description=_("Action %(action)s was created.") % {"action": item},
                item=item,
            )
            messages.success(request, _("The action was created successfully."))
            return redirect("actionplans:action-detail", pk=item.pk)
    return render(
        request,
        "actionplans/action_form.html",
        {"form": form, "page_title": _("New action")},
    )


@login_required
def action_edit(request, pk: int):
    item = get_object_or_404(_scoped_items(request.user), pk=pk)
    if not (
        request.user.is_superuser
        or (
            user_has_capability(request.user, Capability.CONTRIBUTE_ACTION_ITEMS)
            and request.user.department_id == item.action_plan.department_id
        )
    ):
        raise PermissionDenied
    form = ActionRecordForm(request.POST or None, instance=item, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            item = form.save_record()
        except (PermissionDenied, ValidationError) as exc:
            if isinstance(exc, PermissionDenied):
                raise
            form.add_error(None, _validation_message(exc))
        else:
            record_audit_event(
                actor=request.user,
                event_type=AuditEvent.EventType.UPDATED,
                description=_("Action %(action)s was updated.") % {"action": item},
                item=item,
            )
            messages.success(request, _("The action was updated successfully."))
            return redirect("actionplans:action-detail", pk=item.pk)
    return render(
        request,
        "actionplans/action_form.html",
        {"form": form, "page_title": _("Edit action"), "item": item},
    )


@login_required
def request_approval(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    item = get_object_or_404(_scoped_items(request.user), pk=pk)
    form = ApprovalRequestForm(request.POST)
    if form.is_valid():
        try:
            request_item_approval(
                item,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except ValidationError as exc:
            messages.error(request, _validation_message(exc))
        else:
            messages.success(request, _("The approval request was sent."))
    else:
        messages.error(request, _("Explain why this action requires approval."))
    return redirect("actionplans:action-detail", pk=item.pk)


@login_required
def approval_queue(request):
    if can_review_institutional_approvals(request.user):
        approvals = ApprovalRequest.objects.filter(
            status=ApprovalRequest.Status.PENDING
        )
        submitted_plans = ActionPlan.objects.filter(status=ActionPlan.Status.SUBMITTED)
    else:
        approvals = scope_queryset_to_user(
            ApprovalRequest.objects.all(),
            request.user,
            department_field="action_item__action_plan__department",
        ).filter(status=ApprovalRequest.Status.PENDING)
        submitted_plans = scope_queryset_to_user(
            ActionPlan.objects.all(), request.user
        ).filter(status=ActionPlan.Status.SUBMITTED)
    approvals = approvals.select_related(
        "action_item__action_plan__department", "requested_by"
    )
    submitted_plans = submitted_plans.select_related(
        "department", "plan_year", "submitted_by"
    )
    return render(
        request,
        "actionplans/approval_queue.html",
        {
            "approvals": approvals,
            "submitted_plans": submitted_plans,
            "can_review_approvals": can_review_institutional_approvals(request.user),
            "can_review_plans": user_has_capability(
                request.user,
                Capability.REVIEW_ASSIGNED_PLANS,
            )
            or user_has_capability(request.user, Capability.MANAGE_ACTION_PLANS),
            "approval_review_form": ApprovalReviewForm(),
            "plan_review_form": PlanReviewForm(),
        },
    )


@login_required
def review_approval(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    approval = get_object_or_404(ApprovalRequest, pk=pk)
    form = ApprovalReviewForm(request.POST)
    if form.is_valid():
        try:
            review_item_approval(
                approval,
                actor=request.user,
                decision=form.cleaned_data["decision"],
                comment=form.cleaned_data["comment"],
            )
        except ValidationError as exc:
            messages.error(request, _validation_message(exc))
        else:
            messages.success(request, _("The approval decision was recorded."))
    return redirect("actionplans:approval-queue")


@login_required
def submit_action_plan(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    plan = get_object_or_404(ActionPlan, pk=pk)
    try:
        submit_plan(plan, actor=request.user)
    except ValidationError as exc:
        messages.error(request, _validation_message(exc))
    else:
        messages.success(request, _("The action plan was submitted for validation."))
    return redirect("actionplans:action-list")


@login_required
def review_action_plan(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    plan = get_object_or_404(ActionPlan, pk=pk)
    if not user_can_review_department_plans(request.user, plan.department):
        raise PermissionDenied
    form = PlanReviewForm(request.POST)
    if form.is_valid():
        try:
            if form.cleaned_data["decision"] == "validate":
                validate_plan(plan, actor=request.user)
            else:
                return_plan(
                    plan,
                    actor=request.user,
                    reason=form.cleaned_data["reason"],
                )
        except ValidationError as exc:
            messages.error(request, _validation_message(exc))
        else:
            messages.success(request, _("The plan review decision was recorded."))
    return redirect("actionplans:approval-queue")


@login_required
def audit_log(request):
    events = scope_queryset_to_user(
        AuditEvent.objects.select_related(
            "actor", "department", "action_item", "action_plan"
        ),
        request.user,
    )[:200]
    return render(request, "actionplans/audit_log.html", {"events": events})


@login_required
def notifications(request):
    notifications_list = Notification.objects.filter(recipient=request.user)
    Notification.objects.filter(
        recipient=request.user,
        read_at__isnull=True,
    ).update(read_at=timezone.now())
    return render(
        request,
        "actionplans/notifications.html",
        {"notifications": notifications_list},
    )
