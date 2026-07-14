"""Report views."""

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import translation

from apps.actionplans.models import PlanYear
from apps.departments.models import Department
from apps.reports.bilingual import BILINGUAL_TEXT_CONTENT_TYPE, bilingual_action_plan_text
from apps.reports.data import ReportFilters, action_items_for_report
from apps.reports.excel import EXCEL_CONTENT_TYPE, action_plans_workbook
from apps.reports.pdf import PDF_CONTENT_TYPE, action_plans_pdf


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
        except PlanYear.DoesNotExist as exc:
            raise Http404("Plan year not found.") from exc

    plan_year = PlanYear.objects.order_by("-active", "-current_year").first()
    if plan_year is None:
        raise Http404("Plan year not found.")
    return plan_year


def _department(department_id: str | None) -> Department | None:
    if not department_id:
        return None
    try:
        return Department.objects.get(pk=department_id)
    except Department.DoesNotExist as exc:
        raise Http404("Department not found.") from exc
