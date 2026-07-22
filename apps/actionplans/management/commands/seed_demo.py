from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.actionplans.approvals import request_item_approval
from apps.actionplans.audit import (
    action_item_changes,
    action_item_snapshot,
    record_audit_event,
)
from apps.actionplans.models import (
    ActionItem,
    ActionMeasure,
    ActionPlan,
    ApprovalRequest,
    AuditEvent,
    Indicator,
    PlanYear,
)
from apps.departments.models import Department


class Command(BaseCommand):
    help = "Create an immediately usable demonstration workspace."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            required=True,
            help="Password assigned to all demo accounts.",
        )

    def handle(self, *args, **options):
        call_command("seed_departments", verbosity=0)
        year_value = timezone.localdate().year
        plan_year, _ = PlanYear.objects.update_or_create(
            current_year=year_value,
            defaults={"active": True, "closed": False},
        )
        PlanYear.objects.exclude(pk=plan_year.pk).update(active=False)
        departments = {
            department.code: department
            for department in Department.objects.filter(
                code__in=Department.INSTITUTIONAL_CODES
            )
        }
        users = self._users(departments, options["password"])
        today = timezone.localdate()
        records = [
            (
                Department.Code.STUDIES,
                ActionItem.TrackingCategory.STUDENT_ENROLLMENT,
                "Finaliser les inscriptions 2026-2027",
                "Verifier les dossiers et consolider les effectifs par filiere.",
                Decimal("72"),
                today + timedelta(days=30),
                None,
            ),
            (
                Department.Code.STUDIES,
                ActionItem.TrackingCategory.PEDAGOGICAL_VALIDATION,
                "Valider les maquettes pedagogiques",
                "Organiser les commissions de validation des programmes.",
                Decimal("45"),
                today + timedelta(days=50),
                None,
            ),
            (
                Department.Code.RESEARCH,
                ActionItem.TrackingCategory.RESEARCH_GRANT,
                "Financer le projet de recherche Atlas",
                "Valider le montage financier et debloquer la premiere tranche.",
                Decimal("25"),
                today + timedelta(days=20),
                Decimal("350000"),
            ),
            (
                Department.Code.RESEARCH,
                ActionItem.TrackingCategory.PHD_TRACKING,
                "Suivre les soutenances doctorales",
                "Mettre a jour les jalons et les dates previsionnelles.",
                Decimal("60"),
                today - timedelta(days=7),
                None,
            ),
            (
                Department.Code.CONTINUING_EDUCATION,
                ActionItem.TrackingCategory.TRAINEE_REGISTRATION,
                "Ouvrir les inscriptions aux certificats professionnels",
                "Centraliser les candidatures et confirmer les groupes.",
                Decimal("88"),
                today + timedelta(days=12),
                None,
            ),
            (
                Department.Code.CONTINUING_EDUCATION,
                ActionItem.TrackingCategory.CORPORATE_PARTNERSHIP,
                "Renouveler les conventions entreprises",
                "Negocier et signer les conventions arrivees a echeance.",
                Decimal("100"),
                today - timedelta(days=15),
                Decimal("120000"),
            ),
            (
                Department.Code.GENERAL_SECRETARIAT,
                ActionItem.TrackingCategory.BUDGET,
                "Consolider l'execution budgetaire",
                "Rapprocher les engagements et les paiements par direction.",
                Decimal("54"),
                today + timedelta(days=10),
                Decimal("1850000"),
            ),
            (
                Department.Code.GENERAL_SECRETARIAT,
                ActionItem.TrackingCategory.FACILITIES,
                "Planifier la maintenance des locaux",
                "Prioriser les interventions urgentes et suivre les prestataires.",
                Decimal("35"),
                today - timedelta(days=3),
                Decimal("90000"),
            ),
        ]
        indicator_specs = {
            ActionItem.TrackingCategory.STUDENT_ENROLLMENT: (
                "Dossiers d'inscription valides",
                "etudiants",
                1200,
                864,
            ),
            ActionItem.TrackingCategory.PEDAGOGICAL_VALIDATION: (
                "Maquettes validees",
                "maquettes",
                24,
                11,
            ),
            ActionItem.TrackingCategory.RESEARCH_GRANT: (
                "Budget de recherche mobilise",
                "MAD",
                350000,
                87500,
            ),
            ActionItem.TrackingCategory.PHD_TRACKING: (
                "Soutenances planifiees",
                "soutenances",
                18,
                11,
            ),
            ActionItem.TrackingCategory.TRAINEE_REGISTRATION: (
                "Stagiaires inscrits",
                "stagiaires",
                300,
                264,
            ),
            ActionItem.TrackingCategory.CORPORATE_PARTNERSHIP: (
                "Conventions renouvelees",
                "conventions",
                12,
                12,
            ),
            ActionItem.TrackingCategory.BUDGET: (
                "Credits engages",
                "MAD",
                1850000,
                999000,
            ),
            ActionItem.TrackingCategory.FACILITIES: (
                "Interventions terminees",
                "interventions",
                40,
                14,
            ),
        }
        additional_measure_specs = {
            ActionItem.TrackingCategory.STUDENT_ENROLLMENT: (
                "Relancer les dossiers incomplets avant la cloture.",
                Decimal("55"),
            ),
            ActionItem.TrackingCategory.RESEARCH_GRANT: (
                "Verifier les pieces justificatives avec le porteur du projet.",
                Decimal("40"),
            ),
        }

        created_items = []
        for code, category, objective, measure, progress, deadline, budget in records:
            department = departments[code]
            plan, _ = ActionPlan.objects.get_or_create(
                plan_year=plan_year,
                department=department,
                plan_type=ActionPlan.PlanType.ADVANCEMENT,
            )
            item, created = ActionItem.objects.get_or_create(
                action_plan=plan,
                objective=objective,
                defaults={
                    "order": plan.items.count() + 1,
                    "category": category,
                    "measure": measure,
                    "progress_rate": progress,
                    "measure_progress_rate": progress,
                    "deadline": deadline,
                    "budget_amount": budget,
                    "responsible": users[code],
                },
            )
            created_items.append(item)
            ActionMeasure.objects.update_or_create(
                action_item=item,
                order=1,
                defaults={
                    "description": measure,
                    "progress_rate": progress,
                },
            )
            if category in additional_measure_specs:
                extra_measure, extra_progress = additional_measure_specs[category]
                ActionMeasure.objects.update_or_create(
                    action_item=item,
                    order=2,
                    defaults={
                        "description": extra_measure,
                        "progress_rate": extra_progress,
                    },
                )
            item.synchronize_measure_summary()
            label, unit, target, achieved = indicator_specs[category]
            Indicator.objects.update_or_create(
                action_item=item,
                label=label,
                defaults={
                    "unit": unit,
                    "target_value": target,
                    "achieved_value": achieved,
                },
            )
            if created and not item.audit_events.exists():
                record_audit_event(
                    actor=users[code],
                    event_type=AuditEvent.EventType.CREATED,
                    description=f"Action {item} was created.",
                    item=item,
                    changes=action_item_changes(None, action_item_snapshot(item)),
                )

        research_grant = next(
            item
            for item in created_items
            if item.category == ActionItem.TrackingCategory.RESEARCH_GRANT
        )
        if not research_grant.approval_requests.filter(
            status=ApprovalRequest.Status.PENDING
        ).exists():
            request_item_approval(
                research_grant,
                actor=users[Department.Code.RESEARCH],
                reason="Validation du budget de recherche par le Secretariat General.",
            )

        self.stdout.write(self.style.SUCCESS("Demo workspace is ready."))
        self.stdout.write("Accounts (all use the selected password):")
        for username in (
            "admin_demo",
            "etudes_demo",
            "recherche_demo",
            "formation_demo",
            "secretariat_demo",
        ):
            self.stdout.write(f"  - {username}")

    def _users(self, departments, password):
        user_model = get_user_model()
        definitions = {
            "admin": ("admin_demo", user_model.Role.ADMIN, None),
            Department.Code.STUDIES: (
                "etudes_demo",
                user_model.Role.DIRECTION_MANAGER,
                departments[Department.Code.STUDIES],
            ),
            Department.Code.RESEARCH: (
                "recherche_demo",
                user_model.Role.DIRECTION_MANAGER,
                departments[Department.Code.RESEARCH],
            ),
            Department.Code.CONTINUING_EDUCATION: (
                "formation_demo",
                user_model.Role.DIRECTION_MANAGER,
                departments[Department.Code.CONTINUING_EDUCATION],
            ),
            Department.Code.GENERAL_SECRETARIAT: (
                "secretariat_demo",
                user_model.Role.DIRECTION_MANAGER,
                departments[Department.Code.GENERAL_SECRETARIAT],
            ),
        }
        users = {}
        for key, (username, role, department) in definitions.items():
            user, _ = user_model.objects.update_or_create(
                username=username,
                defaults={
                    "role": role,
                    "department": department,
                    "is_active": True,
                    "is_staff": role == user_model.Role.ADMIN,
                },
            )
            user.set_password(password)
            user.save(update_fields=["password"])
            users[key] = user
        return users
