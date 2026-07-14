"""Dashboard metric query helpers."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department
from apps.departments.permissions import scope_queryset_to_user

BLOCKED_OBSERVATION_TERMS = (
    "blocked",
    "bloque",
    "bloqué",
    "متعثر",
    "معرقل",
)


@dataclass(frozen=True)
class DepartmentCompletion:
    department: Department
    action_count: int
    average_completion: Decimal | None


@dataclass(frozen=True)
class YearCompletion:
    calendar_year: int
    plan_type: str
    action_count: int
    average_completion: Decimal | None


@dataclass(frozen=True)
class StatusMetric:
    status: str
    plan_count: int
    action_count: int


@dataclass(frozen=True)
class LateOrBlockedAction:
    action_item: ActionItem
    department: Department
    reason: str


def completion_by_department(*, plan_year: PlanYear, actor) -> tuple[DepartmentCompletion, ...]:
    plans = scope_queryset_to_user(
        ActionPlan.objects.filter(plan_year=plan_year),
        actor,
    )
    items = ActionItem.objects.filter(action_plan__in=plans).select_related(
        "action_plan__department"
    )
    departments = Department.objects.filter(
        id__in=plans.values("department_id"),
    ).order_by("code")
    metrics = []

    for department in departments:
        department_items = [
            item
            for item in items
            if item.action_plan.department_id == department.id
        ]
        progress_values = [
            Decimal(item.progress_rate or 0)
            for item in department_items
        ]
        average = None
        if progress_values:
            average = sum(progress_values, Decimal("0")) / Decimal(len(progress_values))
        metrics.append(
            DepartmentCompletion(
                department=department,
                action_count=len(department_items),
                average_completion=average,
            )
        )
    return tuple(metrics)


def completion_by_year(
    *,
    plan_year: PlanYear,
    actor,
    department: Department | None = None,
) -> tuple[YearCompletion, ...]:
    plans = scope_queryset_to_user(
        ActionPlan.objects.filter(plan_year=plan_year),
        actor,
    )
    if department is not None:
        plans = plans.filter(department=department)

    metrics = []
    plan_types = [
        (ActionPlan.PlanType.BILAN, plan_year.previous_year),
        (ActionPlan.PlanType.ADVANCEMENT, plan_year.current_year),
        (ActionPlan.PlanType.PROJECT, plan_year.next_year),
    ]
    for plan_type, calendar_year in plan_types:
        items = ActionItem.objects.filter(
            action_plan__in=plans.filter(plan_type=plan_type),
        )
        progress_values = [Decimal(item.progress_rate or 0) for item in items]
        average = None
        if progress_values:
            average = sum(progress_values, Decimal("0")) / Decimal(len(progress_values))
        metrics.append(
            YearCompletion(
                calendar_year=calendar_year,
                plan_type=plan_type,
                action_count=len(progress_values),
                average_completion=average,
            )
        )
    return tuple(metrics)


def actions_by_status(*, plan_year: PlanYear, actor) -> tuple[StatusMetric, ...]:
    plans = scope_queryset_to_user(
        ActionPlan.objects.filter(plan_year=plan_year),
        actor,
    )
    metrics = []
    for status, _label in ActionPlan.Status.choices:
        status_plans = plans.filter(status=status)
        metrics.append(
            StatusMetric(
                status=status,
                plan_count=status_plans.count(),
                action_count=ActionItem.objects.filter(
                    action_plan__in=status_plans,
                ).count(),
            )
        )
    return tuple(metrics)


def late_or_blocked_actions(
    *,
    plan_year: PlanYear,
    actor,
    as_of: date | None = None,
) -> tuple[LateOrBlockedAction, ...]:
    if as_of is None:
        as_of = timezone.localdate()

    items = scope_queryset_to_user(
        ActionItem.objects.filter(action_plan__plan_year=plan_year).exclude(
            action_plan__status=ActionPlan.Status.ARCHIVED,
        ),
        actor,
        department_field="action_plan__department",
    ).select_related(
        "action_plan__department",
        "action_plan__plan_year",
    )

    late_filter = Q(deadline__lt=as_of) & (
        Q(progress_rate__lt=100) | Q(progress_rate__isnull=True)
    )
    blocked_filter = Q()
    for term in BLOCKED_OBSERVATION_TERMS:
        blocked_filter |= Q(observations__icontains=term)

    flagged_items = items.filter(late_filter | blocked_filter).order_by(
        "action_plan__department__code",
        "deadline",
        "action_plan__plan_type",
        "order",
        "id",
    )

    metrics = []
    for item in flagged_items:
        is_late = (
            item.deadline is not None
            and item.deadline < as_of
            and (item.progress_rate is None or item.progress_rate < Decimal("100"))
        )
        is_blocked = any(
            term.casefold() in item.observations.casefold()
            for term in BLOCKED_OBSERVATION_TERMS
        )
        if is_late and is_blocked:
            reason = "late_and_blocked"
        elif is_late:
            reason = "late"
        else:
            reason = "blocked"
        metrics.append(
            LateOrBlockedAction(
                action_item=item,
                department=item.action_plan.department,
                reason=reason,
            )
        )
    return tuple(metrics)
