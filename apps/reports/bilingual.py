"""Bilingual report exports."""

from django.utils.translation import gettext as _

from apps.reports.data import ReportFilters, action_items_for_report

BILINGUAL_TEXT_CONTENT_TYPE = "text/plain; charset=utf-8"
UNAVAILABLE = _("Not available")


def bilingual_action_plan_text(*, filters: ReportFilters, actor) -> str:
    lines = [
        "Rapport bilingue / تقرير ثنائي اللغة",
        f"Cycle / الدورة: {filters.plan_year.current_year}",
        "",
    ]
    for item in action_items_for_report(filters=filters, actor=actor):
        department = item.action_plan.department
        lines.extend(
            [
                f"Direction (FR): {department.name_fr}",
                f"المديرية (AR): {department.name_ar}",
                f"Type: {item.action_plan.get_plan_type_display()}",
                f"Objectif (FR): {item.objective or UNAVAILABLE}",
                f"الهدف (AR): {UNAVAILABLE}",
                f"Mesure (FR): {item.measure or UNAVAILABLE}",
                f"الإجراء (AR): {UNAVAILABLE}",
                f"Progression / التقدم: {item.progress_rate or 0}%",
                "",
            ]
        )
    if len(lines) == 3:
        lines.append(_("No action items available."))
    return "\n".join(lines)
