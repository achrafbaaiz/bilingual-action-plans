"""Planning-cycle closure and bilan preparation."""

from dataclasses import dataclass

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.actionplans.audit import action_item_changes, action_item_snapshot, record_audit_event
from apps.actionplans.models import (
    ActionItem,
    ActionItemExtraField,
    ActionMeasure,
    ActionPlan,
    ApprovalRequest,
    AuditEvent,
    Indicator,
    PlanYear,
)


@dataclass(frozen=True)
class RolloverResult:
    source_cycle: PlanYear
    target_cycle: PlanYear
    created_bilan_items: int


def close_and_rollover_plan_year(
    plan_year: PlanYear,
    *,
    actor,
) -> RolloverResult:
    if not user_has_capability(actor, Capability.MANAGE_ACTION_PLANS):
        raise PermissionDenied(_("You cannot close planning cycles."))

    with transaction.atomic():
        source_cycle = PlanYear.objects.select_for_update().get(pk=plan_year.pk)
        if source_cycle.closed:
            raise ValidationError({"cycle": _("This planning cycle is already closed.")})
        if source_cycle.current_year >= 2100:
            raise ValidationError(
                {"cycle": _("A cycle after 2100 cannot be created.")}
            )
        if ActionPlan.objects.filter(
            plan_year=source_cycle,
            status=ActionPlan.Status.SUBMITTED,
        ).exists():
            raise ValidationError(
                {"cycle": _("Resolve submitted plans before closing this cycle.")}
            )
        if ApprovalRequest.objects.filter(
            action_item__action_plan__plan_year=source_cycle,
            status=ApprovalRequest.Status.PENDING,
        ).exists():
            raise ValidationError(
                {"cycle": _("Resolve pending approvals before closing this cycle.")}
            )

        target_cycle, _created = PlanYear.objects.get_or_create(
            current_year=source_cycle.current_year + 1,
            defaults={"active": True, "closed": False},
        )
        if target_cycle.closed:
            raise ValidationError(
                {"cycle": _("The next planning cycle is already closed.")}
            )

        created_items = 0
        source_plans = (
            ActionPlan.objects.filter(
                plan_year=source_cycle,
                plan_type=ActionPlan.PlanType.ADVANCEMENT,
            )
            .select_related("department")
            .prefetch_related(
                "items__responsible",
                "items__indicators",
                "items__measures",
                "items__extra_fields",
            )
        )
        for source_plan in source_plans:
            bilan_plan, _created = ActionPlan.objects.get_or_create(
                plan_year=target_cycle,
                department=source_plan.department,
                plan_type=ActionPlan.PlanType.BILAN,
            )
            next_order = (
                bilan_plan.items.order_by("-order").values_list("order", flat=True).first()
                or 0
            ) + 1
            for source_item in source_plan.items.all():
                if bilan_plan.items.filter(carried_from=source_item).exists():
                    continue
                bilan_item = ActionItem.objects.create(
                    action_plan=bilan_plan,
                    category=source_item.category,
                    responsible=source_item.responsible,
                    order=next_order,
                    objective=source_item.objective,
                    measure=source_item.measure_summary,
                    realization=source_item.description or source_item.realization,
                    progress_rate=source_item.progress_rate,
                    measure_progress_rate=source_item.effective_measure_progress_rate,
                    observations=source_item.observations,
                    description=source_item.description,
                    deadline=source_item.deadline,
                    budget_amount=source_item.budget_amount,
                    source_row_number=source_item.source_row_number,
                    carried_from=source_item,
                )
                next_order += 1
                Indicator.objects.bulk_create(
                    [
                        Indicator(
                            action_item=bilan_item,
                            label=indicator.label,
                            value_type=indicator.value_type,
                            unit=indicator.unit,
                            baseline_value=indicator.baseline_value,
                            target_value=indicator.target_value,
                            achieved_value=indicator.achieved_value,
                            text_value=indicator.text_value,
                        )
                        for indicator in source_item.indicators.all()
                    ]
                )
                ActionItemExtraField.objects.bulk_create(
                    [
                        ActionItemExtraField(
                            action_item=bilan_item,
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
                                action_item=bilan_item,
                                order=measure.order,
                                description=measure.description,
                                progress_rate=measure.progress_rate,
                            )
                            for measure in source_measures
                        ]
                    )
                elif source_item.measure.strip():
                    ActionMeasure.objects.create(
                        action_item=bilan_item,
                        order=1,
                        description=source_item.measure,
                        progress_rate=source_item.effective_measure_progress_rate,
                    )
                snapshot = action_item_snapshot(bilan_item)
                record_audit_event(
                    actor=actor,
                    event_type=AuditEvent.EventType.ROLLED_OVER,
                    description=_(
                        "Commitment %(action)s was carried into the %(year)s bilan."
                    )
                    % {
                        "action": source_item,
                        "year": target_cycle.previous_year,
                    },
                    item=bilan_item,
                    changes={
                        **action_item_changes(None, snapshot),
                        "source_action_item_id": source_item.pk,
                    },
                )
                created_items += 1

            record_audit_event(
                actor=actor,
                event_type=AuditEvent.EventType.ROLLED_OVER,
                description=_("Action plan %(plan)s was closed for year-end rollover.")
                % {"plan": source_plan},
                plan=source_plan,
                changes={
                    "source_cycle": source_cycle.current_year,
                    "target_cycle": target_cycle.current_year,
                    "target_bilan_plan_id": bilan_plan.pk,
                },
            )

        source_cycle.active = False
        source_cycle.closed = True
        source_cycle.closed_by = actor
        source_cycle.closed_at = timezone.now()
        source_cycle.save(
            update_fields=[
                "active",
                "closed",
                "closed_by",
                "closed_at",
                "updated_at",
            ]
        )
        if not target_cycle.active:
            target_cycle.active = True
            target_cycle.save(update_fields=["active", "updated_at"])

    return RolloverResult(
        source_cycle=source_cycle,
        target_cycle=target_cycle,
        created_bilan_items=created_items,
    )
