"""Shared report data queries."""

from dataclasses import dataclass

from django.db.models import QuerySet
from django.utils.translation import gettext as _

from apps.actionplans.models import ActionItem, ActionPlan, PlanYear
from apps.actionplans.visibility import scope_action_plans_to_user
from apps.departments.models import Department


@dataclass(frozen=True)
class ReportFilters:
    plan_year: PlanYear
    department: Department | None = None
    plan_type: str | None = None


def action_items_for_report(
    *,
    filters: ReportFilters,
    actor,
) -> QuerySet[ActionItem]:
    plans = scope_action_plans_to_user(
        ActionPlan.objects.filter(plan_year=filters.plan_year),
        actor,
    )
    if filters.department is not None:
        plans = plans.filter(department=filters.department)
    if filters.plan_type is not None:
        plans = plans.filter(plan_type=filters.plan_type)

    return (
        ActionItem.objects.filter(action_plan__in=plans)
        .select_related("action_plan__department", "action_plan__plan_year")
        .prefetch_related("indicators", "measures", "extra_fields")
        .order_by(
            "action_plan__department__code",
            "action_plan__plan_type",
            "order",
            "id",
        )
    )


def printable_consolidated_report(
    items: list[ActionItem],
    *,
    plan_year: PlanYear,
    plan_type: str,
) -> dict:
    """Build one source-compatible table containing every visible direction."""
    document = report_period_definition(plan_year, plan_type)
    groups_by_department = {}
    groups = []
    action_number = 0

    for item in items:
        department = item.action_plan.department
        group = groups_by_department.get(department.pk)
        if group is None:
            group = {
                "department": department,
                "rows": [],
                "action_count": 0,
            }
            groups_by_department[department.pk] = group
            groups.append(group)

        action_number += 1
        group["action_count"] += 1
        measures = list(item.measures.all()) or [None]
        for index, measure in enumerate(measures):
            group["rows"].append(
                {
                    "item": item,
                    "number": action_number,
                    "measure": (
                        measure.description if measure is not None else item.measure
                    ),
                    "show_action": index == 0,
                    "rowspan": len(measures),
                    "cells": _institutional_tracking_cells(item, measure),
                }
            )

    return {
        **document,
        "headers": _institutional_headers_for_period(
            plan_type,
            document["year"],
        ),
        "column_widths": _institutional_column_widths(plan_type),
        "column_count": len(_institutional_column_widths(plan_type)),
        "groups": groups,
        "action_count": action_number,
        "department_count": len(groups),
    }


def report_period_definition(plan_year: PlanYear, plan_type: str) -> dict:
    """Return translated presentation data for one institutional document."""
    expected_year = {
        ActionPlan.PlanType.BILAN: plan_year.previous_year,
        ActionPlan.PlanType.ADVANCEMENT: plan_year.current_year,
        ActionPlan.PlanType.PROJECT: plan_year.next_year,
    }[plan_type]
    descriptions = {
        ActionPlan.PlanType.BILAN: _(
            "Results and achievements recorded for the completed year."
        ),
        ActionPlan.PlanType.ADVANCEMENT: _(
            "Measures undertaken and their progress during the current year."
        ),
        ActionPlan.PlanType.PROJECT: _(
            "Objectives and operational measures scheduled for the coming year."
        ),
    }
    labels = {
        ActionPlan.PlanType.BILAN: _("Bilan"),
        ActionPlan.PlanType.ADVANCEMENT: _("Action plan"),
        ActionPlan.PlanType.PROJECT: _("Programming"),
    }
    return {
        "value": plan_type,
        "label": labels[plan_type],
        "year": expected_year,
        "title": _institutional_title_for_period(plan_type, expected_year),
        "description": descriptions[plan_type],
        "css_class": plan_type.lower(),
        "uses_progress": plan_type != ActionPlan.PlanType.PROJECT,
    }


def _institutional_title_for_period(plan_type: str, year: int) -> str:
    titles = {
        ActionPlan.PlanType.BILAN: _(
            "Achievement report for programs and projects carried out in %(year)s"
        ),
        ActionPlan.PlanType.ADVANCEMENT: _(
            "Progress status of the institutional action program for %(year)s"
        ),
        ActionPlan.PlanType.PROJECT: _(
            "Institutional action program for %(year)s"
        ),
    }
    return titles[plan_type] % {"year": year}


def _institutional_headers_for_period(
    plan_type: str,
    expected_calendar_year: int,
) -> tuple[str, ...]:
    headers = {
        ActionPlan.PlanType.BILAN: (
            _("No."),
            _("Objective"),
            _("Measures taken"),
            _("Monitoring indicator"),
            _("Forecasts"),
            _("Achievements"),
            _("Observations"),
        ),
        ActionPlan.PlanType.ADVANCEMENT: (
            _("No."),
            _("Objective"),
            _("Action program - Measures and actions undertaken"),
            _("Brief description of achievements / progress status"),
            _("Completion rate"),
            _("Observations"),
        ),
        ActionPlan.PlanType.PROJECT: (
            _("No."),
            _("Objectives set for %(year)s") % {"year": expected_calendar_year},
            _("Operational measures and actions"),
            _("Monitoring indicator"),
            _("Forecasts"),
            _("Observations"),
        ),
    }
    return headers[plan_type]


def _institutional_column_widths(plan_type: str) -> tuple[int, ...]:
    return {
        ActionPlan.PlanType.BILAN: (5, 20, 21, 16, 12, 12, 14),
        ActionPlan.PlanType.ADVANCEMENT: (5, 20, 24, 25, 10, 16),
        ActionPlan.PlanType.PROJECT: (5, 20, 25, 16, 14, 20),
    }[plan_type]


def _institutional_tracking_cells(item, measure) -> tuple[dict, ...]:
    indicators = list(item.indicators.all())
    indicator = indicators[0] if indicators else None
    indicator_label = "\n".join(entry.label for entry in indicators)
    measure_progress = (
        measure.progress_rate
        if measure is not None
        else item.effective_measure_progress_rate
    )

    if item.action_plan.plan_type == ActionPlan.PlanType.ADVANCEMENT:
        return (
            {"value": item.description, "percentage": False},
            {"value": measure_progress, "percentage": True},
            {"value": item.observations, "percentage": False},
        )

    forecast = (
        indicator.target_value
        if indicator is not None and indicator.target_value is not None
        else item.forecast
    )
    if item.action_plan.plan_type == ActionPlan.PlanType.PROJECT:
        return (
            {"value": indicator_label, "percentage": False},
            {"value": forecast, "percentage": False},
            {"value": item.observations, "percentage": False},
        )

    realization = (
        indicator.achieved_value
        if indicator is not None and indicator.achieved_value is not None
        else item.realization
    )
    forecast_is_progress = forecast in (None, "") and measure_progress is not None
    realization_is_progress = (
        realization in (None, "") and measure_progress is not None
    )
    if forecast_is_progress:
        forecast = 100
    if realization_is_progress:
        realization = measure_progress
    return (
        {"value": indicator_label, "percentage": False},
        {"value": forecast, "percentage": forecast_is_progress},
        {"value": realization, "percentage": realization_is_progress},
        {"value": item.observations, "percentage": False},
    )
