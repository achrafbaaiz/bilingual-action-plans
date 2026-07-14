"""Dashboard views."""

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import render

from apps.actionplans.models import PlanYear
from apps.dashboard.exports import dashboard_summary_csv


def index(request):
    return render(request, "dashboard/index.html")


@login_required
def summary_export(request):
    plan_year = _export_plan_year(request.GET.get("plan_year"))
    content = dashboard_summary_csv(plan_year=plan_year, actor=request.user)
    response = HttpResponse(content, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="dashboard-summary-{plan_year.current_year}.csv"'
    )
    return response


def _export_plan_year(plan_year_id: str | None) -> PlanYear:
    if plan_year_id:
        try:
            return PlanYear.objects.get(pk=plan_year_id)
        except PlanYear.DoesNotExist as exc:
            raise Http404("Plan year not found.") from exc

    plan_year = PlanYear.objects.order_by("-active", "-current_year").first()
    if plan_year is None:
        raise Http404("Plan year not found.")
    return plan_year
