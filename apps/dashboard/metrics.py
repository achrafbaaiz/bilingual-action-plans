"""Dashboard metric query helpers."""

from dataclasses import dataclass
from decimal import Decimal

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.departments.models import Department
from apps.departments.permissions import scope_queryset_to_user


@dataclass(frozen=True)
class DepartmentCompletion:
    department: Department
    action_count: int
    average_completion: Decimal | None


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
