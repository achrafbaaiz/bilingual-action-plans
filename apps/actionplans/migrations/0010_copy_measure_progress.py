from django.db import migrations
from django.db.models import F


def copy_existing_progress(apps, schema_editor):
    ActionItem = apps.get_model("actionplans", "ActionItem")
    ActionItem.objects.filter(measure_progress_rate__isnull=True).update(
        measure_progress_rate=F("progress_rate"),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("actionplans", "0009_actionitem_carried_from_and_more"),
    ]

    operations = [
        migrations.RunPython(copy_existing_progress, migrations.RunPython.noop),
    ]
