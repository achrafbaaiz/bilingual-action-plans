from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.db.models.functions import Coalesce
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.accounts.services import user_can_review_department_plans
from apps.actionplans.approvals import (
    cancel_item_approval,
    can_review_institutional_approvals,
    request_item_approval,
    review_item_approval,
)
from apps.actionplans.audit import (
    action_item_changes,
    action_item_snapshot,
    record_audit_event,
)
from apps.actionplans.forms import (
    ActionItemExtraFieldFormSet,
    ActionMeasureFormSet,
    ActionRecordForm,
    ApprovalRequestForm,
    ApprovalReviewForm,
    PlanReviewForm,
    measure_formset_summary,
    save_ordered_extra_fields,
    save_ordered_measures,
)
from apps.actionplans.models import (
    ActionItem,
    ActionPlan,
    ApprovalRequest,
    AuditEvent,
    Notification,
    PlanYear,
)
from apps.actionplans.periods import period_definitions
from apps.actionplans.rollover import close_and_rollover_plan_year
from apps.actionplans.services import return_plan, submit_plan, validate_plan
from apps.actionplans.visibility import (
    scope_action_items_to_user,
    scope_audit_events_to_user,
)
from apps.departments.permissions import scope_queryset_to_user, user_can_access_department


def _scoped_items(actor):
    return scope_action_items_to_user(
        ActionItem.objects.select_related(
            "action_plan__department",
            "action_plan__plan_year",
            "responsible",
        ),
        actor,
    ).prefetch_related("measures")


def _measure_formset(request, *, instance):
    data = None
    initial = None
    if request.method == "POST":
        data = request.POST
        if "measures-TOTAL_FORMS" not in data:
            data = data.copy()
            data["measures-TOTAL_FORMS"] = "1"
            data["measures-INITIAL_FORMS"] = "0"
            data["measures-MIN_NUM_FORMS"] = "1"
            data["measures-MAX_NUM_FORMS"] = "1000"
            data["measures-0-description"] = request.POST.get("measure", "")
            data["measures-0-progress_rate"] = request.POST.get(
                "measure_progress_rate",
                request.POST.get("progress_rate", ""),
            )
            data["measures-0-ORDER"] = "1"
    elif not instance.pk or not instance.measures.exists():
        initial = [
            {
                "description": instance.measure if instance.pk else "",
                "progress_rate": (
                    instance.effective_measure_progress_rate if instance.pk else 0
                ),
            }
        ]
    return ActionMeasureFormSet(
        data,
        instance=instance,
        prefix="measures",
        initial=initial,
    )


def _extra_field_formset(request, *, instance):
    submitted = (
        request.method == "POST" and "extra-TOTAL_FORMS" in request.POST
    )
    return ActionItemExtraFieldFormSet(
        request.POST if submitted else None,
        instance=instance,
        prefix="extra",
    ), submitted


def _validation_message(exc: ValidationError) -> str:
    if hasattr(exc, "message_dict"):
        return " ".join(
            str(message)
            for field_messages in exc.message_dict.values()
            for message in field_messages
        )
    return " ".join(str(message) for message in exc.messages)


def _add_validation_errors(form, exc: ValidationError) -> None:
    if hasattr(exc, "message_dict"):
        for field_name, field_messages in exc.message_dict.items():
            target = field_name if field_name in form.fields else None
            for message in field_messages:
                form.add_error(target, message)
        return
    for message in exc.messages:
        form.add_error(None, message)


_PLAN_READINESS_FIELDS = {
    "items",
    "objective",
    "measure",
    "realization",
    "progress_rate",
    "measure_progress",
    "forecast",
    "indicators",
}
_ACTION_FORM_FOCUS_FIELDS = {
    "objective",
    "measure",
    "measure_progress",
    "realization",
    "forecast",
    "indicator_label",
}


def _is_plan_readiness_error(exc: ValidationError) -> bool:
    return bool(
        hasattr(exc, "message_dict")
        and _PLAN_READINESS_FIELDS.intersection(exc.message_dict)
    )


def _action_form_focus(request) -> str:
    focus = request.GET.get("focus", "")
    return focus if focus in _ACTION_FORM_FOCUS_FIELDS else ""


def _plan_validation_context(request, *, selected_cycle, selected_period):
    validation_id = request.GET.get("validation")
    if not validation_id or selected_cycle is None:
        return None
    try:
        validation_id = int(validation_id)
    except (TypeError, ValueError):
        return None

    plan = (
        ActionPlan.objects.select_related("department", "plan_year")
        .prefetch_related("items__indicators", "items__measures")
        .filter(pk=validation_id, plan_year=selected_cycle)
        .first()
    )
    if (
        plan is None
        or selected_period not in {"ALL", plan.plan_type}
        or plan.status not in {ActionPlan.Status.DRAFT, ActionPlan.Status.RETURNED}
        or plan.plan_year.closed
        or not plan.plan_year.active
    ):
        return None
    can_correct = request.user.is_superuser or (
        user_has_capability(request.user, Capability.CONTRIBUTE_ACTION_ITEMS)
        and request.user.department_id == plan.department_id
    )
    if not can_correct:
        return None

    labels = {
        "objective": _("Objective"),
        "measure": _("Measures"),
        "realization": _("Realization"),
        "progress_rate": _("Objective progress"),
        "measure_progress": _("Measure progress"),
        "forecast": _("Forecast"),
        "indicators": _("Indicator"),
    }
    focus_fields = {
        "objective": "objective",
        "measure": "measure",
        "realization": "realization",
        "progress_rate": "measure_progress",
        "measure_progress": "measure_progress",
        "forecast": "forecast",
        "indicators": "indicator_label",
    }
    rows = []
    for item in plan.items.all():
        issues = []
        for field_name, field_messages in item.submission_errors().items():
            for message in field_messages:
                issues.append(
                    {
                        "label": labels.get(field_name, _("Action")),
                        "message": message,
                        "focus": focus_fields.get(field_name, "objective"),
                    }
                )
        if issues:
            rows.append(
                {
                    "item": item,
                    "issues": issues,
                    "focus": issues[0]["focus"],
                }
            )

    general_errors = []
    if not plan.items.exists():
        general_errors.append(_("Add at least one action item before submission."))
    return {
        "plan": plan,
        "rows": rows,
        "general_errors": general_errors,
        "issue_count": sum(len(row["issues"]) for row in rows)
        + len(general_errors),
    }


def _with_notifications_origin(url: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["from"] = "notifications"
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )


def _redirect_to_detail(name: str, pk: int, *, from_notifications: bool):
    url = reverse(name, args=[pk])
    if from_notifications:
        url = _with_notifications_origin(url)
    return redirect(url)


def _can_edit_item(actor, item: ActionItem) -> bool:
    return bool(
        item.action_plan.status
        in {ActionPlan.Status.DRAFT, ActionPlan.Status.RETURNED}
        and item.action_plan.plan_year.active
        and not item.action_plan.plan_year.closed
        and (
            actor.is_superuser
            or (
                user_has_capability(actor, Capability.CONTRIBUTE_ACTION_ITEMS)
                and actor.department_id == item.action_plan.department_id
            )
        )
    )


def _render_action_detail(request, item: ActionItem, *, approval_form=None):
    can_edit = _can_edit_item(request.user, item)
    has_pending_approval = item.approval_requests.filter(
        status=ApprovalRequest.Status.PENDING
    ).exists()
    return render(
        request,
        "actionplans/action_detail.html",
        {
            "item": item,
            "can_edit": can_edit,
            "can_submit": can_edit and item.action_plan.items.exists(),
            "can_request_approval": can_edit
            and (
                not has_pending_approval
                or bool(approval_form and approval_form.errors)
            ),
            "approval_form": approval_form or ApprovalRequestForm(),
        },
    )


@login_required
def action_list(request):
    items = _scoped_items(request.user)
    selected_cycle = _selected_plan_year(
        request.GET.get("cycle") or request.GET.get("year")
    )
    selected_period = request.GET.get(
        "period",
        "ALL",
    )
    valid_periods = {value for value, _label in ActionPlan.PlanType.choices}
    if selected_period not in valid_periods and selected_period != "ALL":
        selected_period = "ALL"
    selected_status = request.GET.get("status", "")
    query = request.GET.get("q", "").strip()
    if selected_cycle is None:
        items = items.none()
        cycle_items = items
    else:
        items = items.filter(action_plan__plan_year=selected_cycle)
        cycle_items = items
    if selected_period != "ALL":
        items = items.filter(action_plan__plan_type=selected_period)
    if selected_status:
        items = items.filter(action_plan__status=selected_status)
    if query:
        items = items.filter(
            Q(objective__icontains=query)
            | Q(measure__icontains=query)
            | Q(measures__description__icontains=query)
            | Q(responsible__username__icontains=query)
            | Q(responsible__first_name__icontains=query)
            | Q(responsible__last_name__icontains=query)
        ).distinct()
    paginator = Paginator(items, 25)
    page_obj = paginator.get_page(request.GET.get("page"))
    filter_parameters = request.GET.copy()
    filter_parameters.pop("page", None)
    period_rows = []
    if selected_cycle is not None:
        for period in period_definitions(selected_cycle.current_year):
            value = period["value"]
            stats = cycle_items.filter(action_plan__plan_type=value).aggregate(
                count=Count("id"),
                average=Avg(Coalesce("measure_progress_rate", "progress_rate")),
            )
            period_rows.append(
                {
                    **period,
                    "count": stats["count"],
                    "average": stats["average"] or 0,
                    "selected": selected_period == value,
                }
            )
    return render(
        request,
        "actionplans/action_list.html",
        {
            "items": page_obj,
            "page_obj": page_obj,
            "result_count": paginator.count,
            "filter_query": filter_parameters.urlencode(),
            "plan_years": PlanYear.objects.all(),
            "selected_cycle": selected_cycle,
            "period_rows": period_rows,
            "statuses": ActionPlan.Status.choices,
            "selected_year": str(selected_cycle.pk) if selected_cycle else "",
            "selected_period": selected_period,
            "selected_status": selected_status,
            "query": query,
            "plan_validation": _plan_validation_context(
                request,
                selected_cycle=selected_cycle,
                selected_period=selected_period,
            ),
            "can_create": (
                request.user.is_superuser
                or user_has_capability(
                    request.user,
                    Capability.CONTRIBUTE_ACTION_ITEMS,
                )
            )
            and (
                selected_cycle is None
                or (selected_cycle.active and not selected_cycle.closed)
            ),
            "can_close_cycle": bool(
                selected_cycle
                and selected_cycle.active
                and not selected_cycle.closed
                and user_has_capability(
                    request.user,
                    Capability.MANAGE_ACTION_PLANS,
                )
            ),
        },
    )


@login_required
def action_detail(request, pk: int):
    item = get_object_or_404(
        _scoped_items(request.user).prefetch_related(
            "indicators",
            "measures",
            "extra_fields",
            "approval_requests__requested_by",
            "audit_events__actor",
        ),
        pk=pk,
    )
    return _render_action_detail(request, item)


@login_required
def action_create(request):
    if not (
        request.user.is_superuser
        or user_has_capability(request.user, Capability.CONTRIBUTE_ACTION_ITEMS)
    ):
        raise PermissionDenied
    initial = None
    if request.method == "GET":
        initial = {
            "reference_year": request.GET.get("reference_year", ""),
            "plan_type": request.GET.get(
                "plan_type",
                ActionPlan.PlanType.ADVANCEMENT,
            ),
        }
    focus_field = _action_form_focus(request)
    form = ActionRecordForm(
        request.POST if request.method == "POST" else None,
        actor=request.user,
        initial=initial,
        highlight_field=focus_field,
    )
    extra_formset, extra_submitted = _extra_field_formset(
        request,
        instance=form.instance,
    )
    measure_formset = _measure_formset(request, instance=form.instance)
    if request.method == "POST":
        form_is_valid = form.is_valid()
        measures_are_valid = measure_formset.is_valid()
        extra_fields_are_valid = extra_formset.is_valid() if extra_submitted else True
        if form_is_valid and measures_are_valid and extra_fields_are_valid:
            try:
                with transaction.atomic():
                    measure_summary, measure_progress = measure_formset_summary(
                        measure_formset
                    )
                    item = form.save_record(
                        measure_summary=measure_summary,
                        measure_progress_rate=measure_progress,
                    )
                    measure_formset.instance = item
                    save_ordered_measures(measure_formset, item)
                    if extra_submitted:
                        extra_formset.instance = item
                        save_ordered_extra_fields(extra_formset, item)
                    snapshot = action_item_snapshot(item)
                    record_audit_event(
                        actor=request.user,
                        event_type=AuditEvent.EventType.CREATED,
                        description=_("Action %(action)s was created.")
                        % {"action": item},
                        item=item,
                        changes=action_item_changes(None, snapshot),
                    )
            except ValidationError as exc:
                _add_validation_errors(form, exc)
            else:
                messages.success(request, _("The action was created successfully."))
                return redirect("actionplans:action-detail", pk=item.pk)
    return render(
        request,
        "actionplans/action_form.html",
        {
            "form": form,
            "page_title": _("New action"),
            "period_options": form.period_options,
            "return_cycle": form.selected_plan_year,
            "return_period": form["plan_type"].value(),
            "extra_formset": extra_formset,
            "measure_formset": measure_formset,
            "focus_field": focus_field,
        },
    )


@login_required
def action_edit(request, pk: int):
    item = get_object_or_404(
        _scoped_items(request.user).prefetch_related(
            "indicators", "measures", "extra_fields"
        ),
        pk=pk,
    )
    if not (
        request.user.is_superuser
        or (
            user_has_capability(request.user, Capability.CONTRIBUTE_ACTION_ITEMS)
            and request.user.department_id == item.action_plan.department_id
        )
    ):
        raise PermissionDenied
    if not _can_edit_item(request.user, item):
        raise PermissionDenied
    before_snapshot = action_item_snapshot(item)
    focus_field = _action_form_focus(request)
    form = ActionRecordForm(
        request.POST if request.method == "POST" else None,
        instance=item,
        actor=request.user,
        highlight_field=focus_field,
    )
    extra_formset, extra_submitted = _extra_field_formset(
        request,
        instance=item,
    )
    measure_formset = _measure_formset(request, instance=item)
    if request.method == "POST":
        form_is_valid = form.is_valid()
        measures_are_valid = measure_formset.is_valid()
        extra_fields_are_valid = extra_formset.is_valid() if extra_submitted else True
        if form_is_valid and measures_are_valid and extra_fields_are_valid:
            try:
                with transaction.atomic():
                    measure_summary, measure_progress = measure_formset_summary(
                        measure_formset
                    )
                    item = form.save_record(
                        measure_summary=measure_summary,
                        measure_progress_rate=measure_progress,
                    )
                    measure_formset.instance = item
                    save_ordered_measures(measure_formset, item)
                    if extra_submitted:
                        extra_formset.instance = item
                        save_ordered_extra_fields(extra_formset, item)
                    item._prefetched_objects_cache = {}
                    after_snapshot = action_item_snapshot(item)
                    record_audit_event(
                        actor=request.user,
                        event_type=AuditEvent.EventType.UPDATED,
                        description=_("Action %(action)s was updated.")
                        % {"action": item},
                        item=item,
                        changes=action_item_changes(
                            before_snapshot,
                            after_snapshot,
                        ),
                    )
            except (PermissionDenied, ValidationError) as exc:
                if isinstance(exc, PermissionDenied):
                    raise
                _add_validation_errors(form, exc)
            else:
                messages.success(request, _("The action was updated successfully."))
                return redirect("actionplans:action-detail", pk=item.pk)
    return render(
        request,
        "actionplans/action_form.html",
        {
            "form": form,
            "page_title": _("Edit action"),
            "item": item,
            "period_options": form.period_options,
            "return_cycle": form.selected_plan_year,
            "return_period": form["plan_type"].value(),
            "extra_formset": extra_formset,
            "measure_formset": measure_formset,
            "focus_field": focus_field,
        },
    )


@login_required
def close_plan_year(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    plan_year = get_object_or_404(PlanYear, pk=pk)
    try:
        result = close_and_rollover_plan_year(plan_year, actor=request.user)
    except ValidationError as exc:
        messages.error(request, _validation_message(exc))
        return redirect(
            f"{reverse('actionplans:action-list')}?cycle={plan_year.pk}&period=ALL"
        )
    messages.success(
        request,
        _(
            "Cycle closed. %(count)s commitments were prepared in the %(year)s bilan."
        )
        % {
            "count": result.created_bilan_items,
            "year": result.target_cycle.previous_year,
        },
    )
    return redirect(
        f"{reverse('actionplans:action-list')}?cycle={result.target_cycle.pk}"
        f"&period={ActionPlan.PlanType.BILAN}"
    )


def _selected_plan_year(value: str | None) -> PlanYear | None:
    if value:
        try:
            return PlanYear.objects.get(pk=value)
        except (PlanYear.DoesNotExist, TypeError, ValueError):
            pass
    return PlanYear.objects.order_by("-active", "-current_year").first()


@login_required
def request_approval(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    item = get_object_or_404(_scoped_items(request.user), pk=pk)
    if not _can_edit_item(request.user, item):
        raise PermissionDenied
    form = ApprovalRequestForm(request.POST)
    if form.is_valid():
        try:
            request_item_approval(
                item,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
        except ValidationError as exc:
            _add_validation_errors(form, exc)
        else:
            messages.success(request, _("The approval request was sent."))
            return redirect("actionplans:action-detail", pk=item.pk)
    if form.errors:
        return _render_action_detail(request, item, approval_form=form)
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
        },
    )


@login_required
def approval_detail(request, pk: int):
    approval = get_object_or_404(
        ApprovalRequest.objects.select_related(
            "action_item__action_plan__department",
            "action_item__action_plan__plan_year",
            "action_item__responsible",
            "requested_by",
            "reviewed_by",
        ).prefetch_related(
            "action_item__indicators",
            "action_item__measures",
            "action_item__extra_fields",
        ),
        pk=pk,
    )
    if not (
        can_review_institutional_approvals(request.user)
        or user_can_access_department(
            request.user,
            approval.action_item.action_plan.department,
        )
    ):
        raise PermissionDenied
    return _render_approval_detail(request, approval)


def _render_approval_detail(request, approval, *, form=None):
    can_review = (
        can_review_institutional_approvals(request.user)
        and approval.status == ApprovalRequest.Status.PENDING
    )
    return render(
        request,
        "actionplans/approval_detail.html",
        {
            "approval": approval,
            "item": approval.action_item,
            "review_form": form or ApprovalReviewForm(),
            "can_review": can_review,
            "can_cancel": (
                approval.status == ApprovalRequest.Status.PENDING
                and approval.requested_by_id == request.user.pk
                and user_can_access_department(
                    request.user,
                    approval.action_item.action_plan.department,
                )
            ),
        },
    )


@login_required
def review_approval(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    approval = get_object_or_404(
        ApprovalRequest.objects.select_related(
            "action_item__action_plan__department",
            "action_item__action_plan__plan_year",
            "action_item__responsible",
            "requested_by",
            "reviewed_by",
        ).prefetch_related(
            "action_item__indicators",
            "action_item__measures",
            "action_item__extra_fields",
        ),
        pk=pk,
    )
    if not can_review_institutional_approvals(request.user):
        raise PermissionDenied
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
            _add_validation_errors(form, exc)
        else:
            messages.success(request, _("The approval decision was recorded."))
            if request.POST.get("return_to") == "detail":
                return _redirect_to_detail(
                    "actionplans:approval-detail",
                    approval.pk,
                    from_notifications=(
                        request.POST.get("from_notifications") == "1"
                    ),
                )
            return redirect("actionplans:approval-queue")
    if form.errors:
        return _render_approval_detail(request, approval, form=form)
    return redirect("actionplans:approval-queue")


@login_required
def cancel_approval(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    approval = get_object_or_404(
        ApprovalRequest.objects.select_related(
            "action_item__action_plan__department",
            "requested_by",
        ),
        pk=pk,
    )
    try:
        cancel_item_approval(approval, actor=request.user)
    except ValidationError as exc:
        messages.error(request, _validation_message(exc))
    else:
        messages.success(request, _("The approval request was cancelled."))

    destination = (
        "actionplans:approval-detail"
        if request.POST.get("return_to") == "detail"
        else "actionplans:action-detail"
    )
    destination_pk = (
        approval.pk
        if destination.endswith("approval-detail")
        else approval.action_item_id
    )
    return _redirect_to_detail(
        destination,
        destination_pk,
        from_notifications=request.POST.get("from_notifications") == "1",
    )


@login_required
def submit_action_plan(request, pk: int):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    plan = get_object_or_404(ActionPlan, pk=pk)
    try:
        submit_plan(plan, actor=request.user)
    except ValidationError as exc:
        if _is_plan_readiness_error(exc):
            return redirect(
                f"{reverse('actionplans:action-list')}?cycle={plan.plan_year_id}"
                f"&period={plan.plan_type}&validation={plan.pk}"
            )
        messages.error(request, _validation_message(exc))
    else:
        messages.success(request, _("The action plan was submitted for validation."))
    return redirect(
        f"{reverse('actionplans:action-list')}?cycle={plan.plan_year_id}"
        f"&period={plan.plan_type}"
    )


@login_required
def review_action_plan(request, pk: int):
    plan = get_object_or_404(
        ActionPlan.objects.select_related(
            "department",
            "plan_year",
            "submitted_by",
            "validated_by",
        ).prefetch_related(
            "items__responsible",
            "items__indicators",
            "items__measures",
            "items__extra_fields",
        ),
        pk=pk,
    )
    can_review = user_can_review_department_plans(request.user, plan.department)
    if not can_review and not user_can_access_department(request.user, plan.department):
        raise PermissionDenied
    form = PlanReviewForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if not can_review:
            raise PermissionDenied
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
                _add_validation_errors(form, exc)
            else:
                messages.success(request, _("The plan review decision was recorded."))
                if request.POST.get("return_to") == "detail":
                    return _redirect_to_detail(
                        "actionplans:plan-review",
                        plan.pk,
                        from_notifications=(
                            request.POST.get("from_notifications") == "1"
                        ),
                    )
                return redirect("actionplans:approval-queue")
    return render(
        request,
        "actionplans/plan_review_detail.html",
        {
            "plan": plan,
            "items": plan.items.all(),
            "review_form": form,
            "can_review": can_review and plan.status == ActionPlan.Status.SUBMITTED,
        },
    )


@login_required
def audit_log(request):
    events = scope_audit_events_to_user(
        AuditEvent.objects.select_related(
            "actor", "department", "action_item", "action_plan"
        ),
        request.user,
    )
    query = request.GET.get("q", "").strip()
    selected_event = request.GET.get("event", "")
    valid_events = {value for value, _label in AuditEvent.EventType.choices}
    if query:
        events = events.filter(
            Q(description__icontains=query)
            | Q(actor__username__icontains=query)
            | Q(actor__first_name__icontains=query)
            | Q(actor__last_name__icontains=query)
            | Q(action_item__objective__icontains=query)
        )
    if selected_event in valid_events:
        events = events.filter(event_type=selected_event)
    else:
        selected_event = ""
    filter_parameters = request.GET.copy()
    filter_parameters.pop("page", None)
    page_obj = Paginator(events, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "actionplans/audit_log.html",
        {
            "events": page_obj,
            "page_obj": page_obj,
            "query": query,
            "event_types": AuditEvent.EventType.choices,
            "selected_event": selected_event,
            "filter_query": filter_parameters.urlencode(),
        },
    )


@login_required
def notifications(request):
    notifications_list = Notification.objects.filter(recipient=request.user)
    selected_status = request.GET.get("status", "all")
    if selected_status == "unread":
        notifications_list = notifications_list.filter(read_at__isnull=True)
    elif selected_status == "read":
        notifications_list = notifications_list.filter(read_at__isnull=False)
    else:
        selected_status = "all"

    filter_parameters = request.GET.copy()
    filter_parameters.pop("page", None)
    page_obj = Paginator(notifications_list, 30).get_page(request.GET.get("page"))
    return render(
        request,
        "actionplans/notifications.html",
        {
            "notifications": page_obj,
            "page_obj": page_obj,
            "selected_status": selected_status,
            "filter_query": filter_parameters.urlencode(),
        },
    )


@login_required
def open_notification(request, pk: int):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    notification = get_object_or_404(
        Notification,
        pk=pk,
        recipient=request.user,
    )
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])

    target = notification.link
    parts = urlsplit(target)
    if parts.scheme or parts.netloc or not parts.path.startswith("/"):
        target = reverse("actionplans:notifications")
    else:
        target = _with_notifications_origin(target)
    return redirect(target)


@login_required
def mark_all_notifications_read(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    updated = Notification.objects.filter(
        recipient=request.user,
        read_at__isnull=True,
    ).update(read_at=timezone.now())
    if updated:
        messages.success(request, _("All notifications were marked as read."))
    else:
        messages.info(request, _("There are no unread notifications."))
    return redirect("actionplans:notifications")
