from datetime import timedelta

from django.db import migrations


QUEUE_LINK = "/actions/approvals/"
ACTION_LIST_LINK = "/actions/"
MATCH_WINDOW = timedelta(seconds=10)


def _closest(records, timestamp, timestamp_field):
    records = list(records)
    if not records:
        return None
    return min(
        records,
        key=lambda record: abs(getattr(record, timestamp_field) - timestamp),
    )


def repair_notification_links(apps, schema_editor):
    Notification = apps.get_model("actionplans", "Notification")
    ApprovalRequest = apps.get_model("actionplans", "ApprovalRequest")
    ActionPlan = apps.get_model("actionplans", "ActionPlan")

    for notification in Notification.objects.filter(link=QUEUE_LINK).iterator():
        start = notification.created_at - MATCH_WINDOW
        end = notification.created_at + MATCH_WINDOW
        approvals = ApprovalRequest.objects.filter(
            created_at__range=(start, end),
        ).select_related("action_item")
        matching_approvals = [
            approval
            for approval in approvals
            if f"{approval.action_item.order}. {approval.action_item.objective[:80]}"
            in notification.body
        ]
        approval = _closest(
            matching_approvals,
            notification.created_at,
            "created_at",
        )
        if approval is not None:
            notification.link = f"/actions/approvals/{approval.pk}/"
            notification.save(update_fields=["link"])
            continue

        plan = _closest(
            ActionPlan.objects.filter(submitted_at__range=(start, end)),
            notification.created_at,
            "submitted_at",
        )
        if plan is not None:
            notification.link = f"/actions/plans/{plan.pk}/review/"
            notification.save(update_fields=["link"])

    for notification in Notification.objects.filter(link=ACTION_LIST_LINK).iterator():
        start = notification.created_at - MATCH_WINDOW
        end = notification.created_at + MATCH_WINDOW
        plan = _closest(
            ActionPlan.objects.filter(updated_at__range=(start, end)),
            notification.created_at,
            "updated_at",
        )
        if plan is not None:
            notification.link = (
                f"/actions/?cycle={plan.plan_year_id}&period={plan.plan_type}"
            )
            notification.save(update_fields=["link"])


class Migration(migrations.Migration):
    dependencies = [("actionplans", "0006_actionitem_budget_amount_actionitem_category_and_more")]

    operations = [
        migrations.RunPython(repair_notification_links, migrations.RunPython.noop),
    ]
