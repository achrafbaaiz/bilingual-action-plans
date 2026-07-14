from django.core.management.base import BaseCommand

from apps.departments.models import Department


class Command(BaseCommand):
    help = "Create or update the canonical departments."

    def handle(self, *args, **options):
        Department.objects.exclude(
            code__in=Department.INSTITUTIONAL_CODES,
        ).update(active=False)
        created = 0
        updated = 0

        for code, values in Department.CANONICAL_DEPARTMENTS.items():
            department, was_created = Department.objects.update_or_create(
                code=code,
                defaults={
                    **values,
                    "active": True,
                },
            )
            if was_created:
                created += 1
            elif department:
                updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded departments: {created} created, {updated} updated.",
            ),
        )
