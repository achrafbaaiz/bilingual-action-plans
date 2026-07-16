from django.utils.translation import gettext_lazy as _

from apps.actionplans.models import ActionPlan


PERIOD_LABELS = {
    ActionPlan.PlanType.BILAN: _("Bilan"),
    ActionPlan.PlanType.ADVANCEMENT: _("Current tracking"),
    ActionPlan.PlanType.PROJECT: _("Programming"),
}


def period_definitions(reference_year: int) -> tuple[dict, ...]:
    return (
        {
            "value": ActionPlan.PlanType.BILAN,
            "year": reference_year - 1,
            "label": PERIOD_LABELS[ActionPlan.PlanType.BILAN],
        },
        {
            "value": ActionPlan.PlanType.ADVANCEMENT,
            "year": reference_year,
            "label": PERIOD_LABELS[ActionPlan.PlanType.ADVANCEMENT],
        },
        {
            "value": ActionPlan.PlanType.PROJECT,
            "year": reference_year + 1,
            "label": PERIOD_LABELS[ActionPlan.PlanType.PROJECT],
        },
    )
