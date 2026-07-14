"""Report views."""

from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q, Sum
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import translation

from apps.actionplans.models import PlanYear
from apps.departments.models import Department
from apps.departments.permissions import scope_queryset_to_user
from apps.reports.bilingual import BILINGUAL_TEXT_CONTENT_TYPE, bilingual_action_plan_text
from apps.reports.data import ReportFilters, action_items_for_report
from apps.reports.excel import EXCEL_CONTENT_TYPE, action_plans_workbook
from apps.reports.pdf import PDF_CONTENT_TYPE, action_plans_pdf


@login_required
def index(request):
    plan_year = _plan_year_or_none(request.GET.get("plan_year"))
    department = _department(request.GET.get("department"))
    departments = scope_queryset_to_user(
        Department.objects.filter(active=True),
        request.user,
        department_field="id",
    )
    if department is not None and not departments.filter(pk=department.pk).exists():
        department = None
    context = {
        "plan_year": plan_year,
        "plan_years": PlanYear.objects.all(),
        "department": department,
        "departments": departments,
        "item_count": 0,
        "average_progress": 0,
        "completed_count": 0,
        "total_budget": 0,
        "query_string": "",
    }
    if plan_year is not None:
        filters = ReportFilters(plan_year=plan_year, department=department)
        items = action_items_for_report(filters=filters, actor=request.user)
        summary = items.aggregate(
            item_count=Count("id"),
            average_progress=Avg("progress_rate"),
            completed_count=Count("id", filter=Q(progress_rate=100)),
            total_budget=Sum("budget_amount"),
        )
        query_parameters = {"plan_year": plan_year.pk}
        if department is not None:
            query_parameters["department"] = department.pk
        context.update(
            {
                "item_count": summary["item_count"],
                "average_progress": summary["average_progress"] or 0,
                "completed_count": summary["completed_count"],
                "total_budget": summary["total_budget"] or 0,
                "query_string": urlencode(query_parameters),
            }
        )
    return render(request, "reports/index.html", context)


@login_required
def action_plans_excel(request):
    filters = _report_filters(request)
    content = action_plans_workbook(
        filters=filters,
        actor=request.user,
        language=request.LANGUAGE_CODE,
    )
    response = HttpResponse(content, content_type=EXCEL_CONTENT_TYPE)
    response["Content-Disposition"] = (
        f'attachment; filename="action-plans-{filters.plan_year.current_year}.xlsx"'
    )
    return response


@login_required
def action_plans_pdf_view(request):
    filters = _report_filters(request)
    content = action_plans_pdf(filters=filters, actor=request.user)
    response = HttpResponse(content, content_type=PDF_CONTENT_TYPE)
    response["Content-Disposition"] = (
        f'attachment; filename="action-plans-{filters.plan_year.current_year}.pdf"'
    )
    return response


@login_required
def bilingual_action_plans_text(request):
    filters = _report_filters(request)
    content = bilingual_action_plan_text(filters=filters, actor=request.user)
    response = HttpResponse(content, content_type=BILINGUAL_TEXT_CONTENT_TYPE)
    response["Content-Disposition"] = (
        f'attachment; filename="action-plans-bilingual-{filters.plan_year.current_year}.txt"'
    )
    return response


@login_required
def printable_action_plans(request):
    filters = _report_filters(request)
    mode = request.GET.get("mode", "fr")
    if mode not in {"fr", "ar", "bilingual"}:
        mode = "fr"
    items = action_items_for_report(filters=filters, actor=request.user)
    context = {
        "filters": filters,
        "items": items,
        "mode": mode,
        "is_bilingual": mode == "bilingual",
        "is_arabic": mode == "ar",
    }
    if mode in {"fr", "ar"}:
        with translation.override(mode):
            return render(request, "reports/action_plans_print.html", context)
    return render(request, "reports/action_plans_print.html", context)


def _report_filters(request) -> ReportFilters:
    plan_year = _plan_year(request.GET.get("plan_year"))
    department = _department(request.GET.get("department"))
    return ReportFilters(plan_year=plan_year, department=department)


def _plan_year(plan_year_id: str | None) -> PlanYear:
    if plan_year_id:
        try:
            return PlanYear.objects.get(pk=plan_year_id)
        except (PlanYear.DoesNotExist, ValueError) as exc:
            raise Http404("Plan year not found.") from exc

    plan_year = PlanYear.objects.order_by("-active", "-current_year").first()
    if plan_year is None:
        raise Http404("Plan year not found.")
    return plan_year


def _plan_year_or_none(plan_year_id: str | None) -> PlanYear | None:
    try:
        return _plan_year(plan_year_id)
    except Http404:
        return None


def _department(department_id: str | None) -> Department | None:
    if not department_id:
        return None
    try:
        return Department.objects.get(pk=department_id)
    except (Department.DoesNotExist, ValueError) as exc:
        raise Http404("Department not found.") from exc
