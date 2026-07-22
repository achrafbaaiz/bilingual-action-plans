"""Report views."""

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone, translation

from apps.actionplans.models import ActionPlan, PlanYear
from apps.departments.models import Department
from apps.reports.bilingual import BILINGUAL_TEXT_CONTENT_TYPE, bilingual_action_plan_text
from apps.reports.data import (
    ReportFilters,
    action_items_for_report,
    printable_consolidated_report,
    report_period_definition,
)
from apps.reports.excel import (
    EXCEL_CONTENT_TYPE,
    action_plans_workbook,
)
from apps.reports.pdf import PDF_CONTENT_TYPE, action_plans_pdf


@login_required
def index(request):
    document_groups = []
    plan_years = list(PlanYear.objects.order_by("-active", "-current_year"))
    current_year = timezone.localdate().year
    default_plan_year = next(
        (
            plan_year
            for plan_year in plan_years
            if plan_year.active and plan_year.current_year == current_year
        ),
        plan_years[0] if plan_years else None,
    )
    for plan_year in plan_years:
        documents = []
        for plan_type in (
            ActionPlan.PlanType.BILAN,
            ActionPlan.PlanType.ADVANCEMENT,
            ActionPlan.PlanType.PROJECT,
        ):
            documents.append(
                {
                    **report_period_definition(plan_year, plan_type),
                    "key": f"{plan_year.pk}:{plan_type}",
                    "selected": (
                        plan_year == default_plan_year
                        and plan_type == ActionPlan.PlanType.ADVANCEMENT
                    ),
                }
            )
        document_groups.append(
            {
                "plan_year": plan_year,
                "documents": documents,
            }
        )
    context = {
        "document_groups": document_groups,
        "has_documents": bool(document_groups),
    }
    return render(request, "reports/index.html", context)


@login_required
def action_plans_excel(request):
    filters = _report_filters(request)
    language = _excel_language(request)
    content = action_plans_workbook(
        filters=filters,
        actor=request.user,
        language=language,
    )
    response = HttpResponse(content, content_type=EXCEL_CONTENT_TYPE)
    if filters.plan_type is not None:
        document = report_period_definition(filters.plan_year, filters.plan_type)
        report_name = {
            ActionPlan.PlanType.BILAN: "bilan",
            ActionPlan.PlanType.ADVANCEMENT: "avancement",
            ActionPlan.PlanType.PROJECT: "programmation",
        }[filters.plan_type]
        filename = f"{report_name}-{document['year']}.xlsx"
    else:
        filename = f"action-plans-{filters.plan_year.current_year}.xlsx"
    response["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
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
    filters = _report_filters(
        request,
        default_plan_type=ActionPlan.PlanType.ADVANCEMENT,
    )
    mode = request.GET.get("mode") or request.LANGUAGE_CODE
    if mode not in {"fr", "ar", "bilingual"}:
        mode = "fr"
    if mode in {"fr", "ar"}:
        with translation.override(mode):
            context = _printable_context(
                filters=filters,
                actor=request.user,
                mode=mode,
            )
            return render(request, "reports/action_plans_print.html", context)
    with translation.override("fr"):
        context = _printable_context(
            filters=filters,
            actor=request.user,
            mode=mode,
        )
    return render(request, "reports/action_plans_print.html", context)


def _printable_context(*, filters, actor, mode):
    items = list(action_items_for_report(filters=filters, actor=actor))
    return {
        "filters": filters,
        "report": printable_consolidated_report(
            items,
            plan_year=filters.plan_year,
            plan_type=filters.plan_type,
        ),
        "mode": mode,
        "is_bilingual": mode == "bilingual",
        "is_arabic": mode == "ar",
    }


def _report_filters(
    request,
    *,
    default_plan_type: str | None = None,
) -> ReportFilters:
    document_key = request.GET.get("document")
    if document_key:
        try:
            plan_year_id, plan_type_value = document_key.split(":", 1)
        except ValueError as exc:
            raise Http404("Report document not found.") from exc
        if not plan_year_id or not plan_type_value:
            raise Http404("Report document not found.")
        plan_year = _plan_year(plan_year_id)
        plan_type = _report_plan_type(plan_type_value)
    else:
        plan_year = _plan_year(request.GET.get("plan_year"))
        plan_type = _report_plan_type(request.GET.get("plan_type"))
    if plan_type is None:
        plan_type = default_plan_type
    department = _department(request.GET.get("department"))
    return ReportFilters(
        plan_year=plan_year,
        department=department,
        plan_type=plan_type,
    )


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


def _department(department_id: str | None) -> Department | None:
    if not department_id:
        return None
    try:
        return Department.objects.get(pk=department_id)
    except (Department.DoesNotExist, ValueError) as exc:
        raise Http404("Department not found.") from exc


def _report_plan_type(value: str | None) -> str | None:
    if not value:
        return None
    valid_types = {choice for choice, _label in ActionPlan.PlanType.choices}
    if value not in valid_types:
        raise Http404("Report period not found.")
    return value


def _excel_language(request) -> str:
    mode = request.GET.get("mode")
    if mode in {"fr", "ar"}:
        return mode
    return request.LANGUAGE_CODE if request.LANGUAGE_CODE in {"fr", "ar"} else "fr"
