"""Deterministic generation helpers for project action plans."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.actionplans.models import ActionItem, ActionPlan, Indicator
from apps.departments.permissions import user_can_access_department


def generate_next_year_project_plan(*, plan_year, department, actor) -> ActionPlan:
    if not user_can_access_department(actor, department):
        raise PermissionDenied(_("You cannot generate a plan for this department."))
    if not user_has_capability(actor, Capability.CONTRIBUTE_ACTION_ITEMS):
        raise PermissionDenied(_("You cannot generate action plans."))

    if ActionPlan.objects.filter(
        plan_year=plan_year,
        department=department,
        plan_type=ActionPlan.PlanType.PROJECT,
    ).exists():
        raise ValidationError(
            {"plan_type": _("A next-year project plan already exists.")}
        )

    source_plans = ActionPlan.objects.filter(
        plan_year=plan_year,
        department=department,
        plan_type__in=[
            ActionPlan.PlanType.BILAN,
            ActionPlan.PlanType.ADVANCEMENT,
        ],
    ).prefetch_related("items__indicators")
    source_items = [
        item
        for plan in source_plans
        for item in plan.items.all()
        if should_roll_forward_item(plan, item)
    ]
    if not source_items:
        raise ValidationError(
            {"items": _("No previous or current action items can generate a project.")}
        )

    with transaction.atomic():
        project_plan = ActionPlan.objects.create(
            plan_year=plan_year,
            department=department,
            plan_type=ActionPlan.PlanType.PROJECT,
            status=ActionPlan.Status.DRAFT,
        )
        for order, source_item in enumerate(source_items, start=1):
            new_item = ActionItem.objects.create(
                action_plan=project_plan,
                order=order,
                objective=source_item.objective,
                measure=source_item.measure,
                forecast=source_item.forecast or source_item.measure,
                observations=source_item.observations,
                deadline=None,
            )
            if source_item.indicators.exists():
                for source_indicator in source_item.indicators.all():
                    Indicator.objects.create(
                        action_item=new_item,
                        label=source_indicator.label,
                        value_type=source_indicator.value_type,
                        unit=source_indicator.unit,
                        baseline_value=source_indicator.achieved_value
                        or source_indicator.baseline_value,
                        target_value=source_indicator.target_value,
                        text_value=source_indicator.text_value,
                    )
            else:
                Indicator.objects.create(
                    action_item=new_item,
                    label=_("Completion rate"),
                    unit="%",
                    baseline_value=source_item.progress_rate,
                    target_value=100,
                )
    return project_plan


def should_roll_forward_item(plan: ActionPlan, item: ActionItem) -> bool:
    if plan.plan_type == ActionPlan.PlanType.ADVANCEMENT:
        return item.progress_rate is None or item.progress_rate < 100
    if plan.plan_type == ActionPlan.PlanType.BILAN:
        return not item.realization.strip()
    return False
