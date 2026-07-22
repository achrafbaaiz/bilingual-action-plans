"""Deterministic generation helpers for project action plans."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.actionplans.audit import action_item_changes, action_item_snapshot, record_audit_event
from apps.actionplans.models import (
    ActionItem,
    ActionItemExtraField,
    ActionMeasure,
    ActionPlan,
    AuditEvent,
    Indicator,
)
from apps.departments.permissions import user_can_access_department


def generate_next_year_project_plan(*, plan_year, department, actor) -> ActionPlan:
    if plan_year.closed or not plan_year.active:
        raise ValidationError(
            {"plan_year": _("Closed or inactive planning cycles are read-only.")}
        )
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
    ).prefetch_related("items__indicators", "items__measures", "items__extra_fields")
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
                measure=source_item.measure_summary,
                forecast=source_item.forecast or source_item.measure_summary,
                progress_rate=0,
                measure_progress_rate=0,
                observations=source_item.observations,
                deadline=None,
                carried_from=source_item,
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
                    baseline_value=source_item.effective_measure_progress_rate,
                    target_value=100,
                )
            ActionItemExtraField.objects.bulk_create(
                [
                    ActionItemExtraField(
                        action_item=new_item,
                        label=field.label,
                        value=field.value,
                        order=field.order,
                    )
                    for field in source_item.extra_fields.all()
                ]
            )
            source_measures = list(source_item.measures.all())
            if source_measures:
                ActionMeasure.objects.bulk_create(
                    [
                        ActionMeasure(
                            action_item=new_item,
                            order=measure.order,
                            description=measure.description,
                            progress_rate=0,
                        )
                        for measure in source_measures
                    ]
                )
            elif source_item.measure.strip():
                ActionMeasure.objects.create(
                    action_item=new_item,
                    order=1,
                    description=source_item.measure,
                    progress_rate=0,
                )
            record_audit_event(
                actor=actor,
                event_type=AuditEvent.EventType.ROLLED_OVER,
                description=_("Action %(action)s was carried into next-year programming.")
                % {"action": source_item},
                item=new_item,
                changes={
                    **action_item_changes(None, action_item_snapshot(new_item)),
                    "source_action_item_id": source_item.pk,
                },
            )
    return project_plan


def should_roll_forward_item(plan: ActionPlan, item: ActionItem) -> bool:
    if plan.plan_type == ActionPlan.PlanType.ADVANCEMENT:
        progress = item.effective_measure_progress_rate
        return progress is None or progress < 100
    if plan.plan_type == ActionPlan.PlanType.BILAN:
        return not item.realization.strip()
    return False
