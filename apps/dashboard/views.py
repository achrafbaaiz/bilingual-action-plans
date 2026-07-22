"""Role-aware operational dashboard views."""

from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.db.models.functions import Coalesce
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.actionplans.approvals import can_review_institutional_approvals
from apps.actionplans.models import (
    ActionItem,
    ActionPlan,
    ApprovalRequest,
    Indicator,
    PlanYear,
)
from apps.actionplans.periods import period_definitions
from apps.actionplans.visibility import (
    scope_action_plans_to_user,
    user_can_view_all_actions,
)
from apps.dashboard.exports import dashboard_summary_csv
from apps.departments.models import Department
from apps.departments.permissions import scope_queryset_to_user


@login_required
def index(request):
    plan_year = _selected_plan_year(request.GET.get("plan_year"))
    context = {
        "plan_year": plan_year,
        "plan_years": PlanYear.objects.all(),
        "department_rows": (),
        "category_rows": (),
        "recent_actions": (),
        "indicators": (),
        "total_actions": 0,
        "average_progress": Decimal("0"),
        "average_measure_progress": Decimal("0"),
        "completed_actions": 0,
        "late_actions": 0,
        "pending_plans": 0,
        "pending_approvals": 0,
        "period_rows": (),
        "institution_wide": user_can_view_all_actions(request.user),
    }
    if plan_year is None:
        return render(request, "dashboard/index.html", context)

    plans = scope_action_plans_to_user(
        ActionPlan.objects.filter(plan_year=plan_year),
        request.user,
    )
    items = ActionItem.objects.filter(action_plan__in=plans)
    today = timezone.localdate()
    aggregate = items.aggregate(
        total=Count("id"),
        average=Avg("progress_rate"),
        measure_average=Avg(Coalesce("measure_progress_rate", "progress_rate")),
        completed=Count(
            "id",
            filter=Q(measure_progress_rate=100)
            | Q(measure_progress_rate__isnull=True, progress_rate=100),
        ),
        late=Count(
            "id",
            filter=Q(deadline__lt=today)
            & (
                Q(measure_progress_rate__lt=100)
                | Q(
                    measure_progress_rate__isnull=True,
                    progress_rate__lt=100,
                )
                | Q(
                    measure_progress_rate__isnull=True,
                    progress_rate__isnull=True,
                )
            ),
        ),
    )

    departments = Department.objects.filter(
        active=True,
        code__in=Department.INSTITUTIONAL_CODES,
    )
    if not user_can_view_all_actions(request.user):
        departments = scope_queryset_to_user(
            departments,
            request.user,
            department_field="id",
        )
    department_rows = []
    for department in departments:
        department_items = items.filter(action_plan__department=department)
        stats = department_items.aggregate(
            count=Count("id"),
            average=Avg(Coalesce("measure_progress_rate", "progress_rate")),
        )
        department_rows.append(
            {
                "department": department,
                "count": stats["count"],
                "average": stats["average"] or Decimal("0"),
            }
        )

    category_rows = []
    for row in items.values("category").annotate(count=Count("id")).order_by("-count"):
        category_rows.append(
            {
                "label": ActionItem.TrackingCategory(row["category"]).label,
                "count": row["count"],
            }
        )

    period_rows = []
    for period in period_definitions(plan_year.current_year):
        value = period["value"]
        stats = items.filter(action_plan__plan_type=value).aggregate(
            count=Count("id"),
            average=Avg(Coalesce("measure_progress_rate", "progress_rate")),
        )
        period_rows.append(
            {
                **period,
                "count": stats["count"],
                "average": stats["average"] or Decimal("0"),
            }
        )

    approval_query = ApprovalRequest.objects.filter(
        status=ApprovalRequest.Status.PENDING,
        action_item__action_plan__plan_year=plan_year,
    )
    if not can_review_institutional_approvals(request.user):
        approval_query = scope_queryset_to_user(
            approval_query,
            request.user,
            department_field="action_item__action_plan__department",
        )

    context.update(
        {
            "department_rows": department_rows,
            "category_rows": category_rows,
            "recent_actions": items.select_related(
                "action_plan__department", "responsible"
            ).prefetch_related("measures").order_by("-updated_at")[:6],
            "indicators": Indicator.objects.filter(action_item__in=items)
            .select_related("action_item__action_plan__department")
            .order_by("action_item__action_plan__department__code", "label")[:8],
            "total_actions": aggregate["total"],
            "average_progress": aggregate["average"] or Decimal("0"),
            "average_measure_progress": aggregate["measure_average"]
            or Decimal("0"),
            "completed_actions": aggregate["completed"],
            "late_actions": aggregate["late"],
            "pending_plans": plans.filter(status=ActionPlan.Status.SUBMITTED).count(),
            "pending_approvals": approval_query.count(),
            "period_rows": period_rows,
        }
    )
    return render(request, "dashboard/index.html", context)


@login_required
def summary_export(request):
    plan_year = _export_plan_year(request.GET.get("plan_year"))
    content = dashboard_summary_csv(plan_year=plan_year, actor=request.user)
    response = HttpResponse(content, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="dashboard-summary-{plan_year.current_year}.csv"'
    )
    return response


def _selected_plan_year(plan_year_id: str | None) -> PlanYear | None:
    if plan_year_id:
        try:
            return PlanYear.objects.get(pk=plan_year_id)
        except (PlanYear.DoesNotExist, ValueError):
            return None
    return PlanYear.objects.order_by("-active", "-current_year").first()


def _export_plan_year(plan_year_id: str | None) -> PlanYear:
    plan_year = _selected_plan_year(plan_year_id)
    if plan_year is None:
        raise Http404("Plan year not found.")
    return plan_year
