"""Shared report data queries."""

from dataclasses import dataclass

from django.db.models import QuerySet

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department
from apps.departments.permissions import scope_queryset_to_user


@dataclass(frozen=True)
class ReportFilters:
    plan_year: PlanYear
    department: Department | None = None


def action_items_for_report(
    *,
    filters: ReportFilters,
    actor,
) -> QuerySet[ActionItem]:
    plans = scope_queryset_to_user(
        ActionPlan.objects.filter(plan_year=filters.plan_year),
        actor,
    )
    if filters.department is not None:
        plans = plans.filter(department=filters.department)

    return (
        ActionItem.objects.filter(action_plan__in=plans)
        .select_related("action_plan__department", "action_plan__plan_year")
        .prefetch_related("indicators")
        .order_by(
            "action_plan__department__code",
            "action_plan__plan_type",
            "order",
            "id",
        )
    )
