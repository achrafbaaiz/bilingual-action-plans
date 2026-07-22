"""Action item editing services."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from apps.accounts.permissions import Capability, user_has_capability
from apps.actionplans.models import ActionItem, ActionMeasure, ActionPlan
from apps.departments.permissions import user_can_access_department


EDITABLE_STATUSES = {
    ActionPlan.Status.DRAFT,
    ActionPlan.Status.RETURNED,
}


def ensure_can_edit_plan(plan: ActionPlan, *, actor) -> None:
    if plan.status not in EDITABLE_STATUSES:
        raise ValidationError({"status": _("Only draft or returned plans can be edited.")})
    if plan.plan_year.closed or not plan.plan_year.active:
        raise ValidationError(
            {"plan_year": _("Closed or inactive planning cycles are read-only.")}
        )
    if not user_can_access_department(actor, plan.department):
        raise PermissionDenied(_("You cannot edit a plan outside your department."))
    if not user_has_capability(actor, Capability.CONTRIBUTE_ACTION_ITEMS):
        raise PermissionDenied(_("You cannot edit action items."))


def create_action_item(plan: ActionPlan, *, actor, **fields) -> ActionItem:
    ensure_can_edit_plan(plan, actor=actor)
    order = fields.pop("order", None) or next_action_item_order(plan)
    with transaction.atomic():
        item = ActionItem.objects.create(action_plan=plan, order=order, **fields)
        item.full_clean()
        item.save()
        if item.measure.strip():
            ActionMeasure.objects.create(
                action_item=item,
                order=1,
                description=item.measure,
                progress_rate=item.measure_progress_rate,
            )
    return item


def update_action_item(item: ActionItem, *, actor, **fields) -> ActionItem:
    ensure_can_edit_plan(item.action_plan, actor=actor)
    measure_was_updated = "measure" in fields
    for field, value in fields.items():
        setattr(item, field, value)
    with transaction.atomic():
        item.full_clean()
        item.save()
        if measure_was_updated and not item.measures.exists() and item.measure.strip():
            ActionMeasure.objects.create(
                action_item=item,
                order=1,
                description=item.measure,
                progress_rate=item.measure_progress_rate,
            )
    return item


def delete_action_item(item: ActionItem, *, actor) -> None:
    ensure_can_edit_plan(item.action_plan, actor=actor)
    item.delete()


def next_action_item_order(plan: ActionPlan) -> int:
    last_item = plan.items.order_by("-order").first()
    if last_item is None:
        return 1
    return last_item.order + 1
