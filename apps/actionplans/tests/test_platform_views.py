from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.actionplans.models import (
    ActionItem,
    ActionPlan,
    ApprovalRequest,
    AuditEvent,
    Notification,
    PlanYear,
)
from apps.departments.models import Department


class OperationalPlatformViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.studies = Department.objects.create(
            code=Department.Code.STUDIES,
            name_fr="Direction des Etudes",
            name_ar="مديرية الدراسات",
        )
        cls.research = Department.objects.create(
            code=Department.Code.RESEARCH,
            name_fr="Direction de la Recherche",
            name_ar="مديرية البحث العلمي",
        )
        cls.secretariat = Department.objects.create(
            code=Department.Code.GENERAL_SECRETARIAT,
            name_fr="Secretariat General",
            name_ar="الكتابة العامة",
        )
        cls.year = PlanYear.objects.create(current_year=2026)
        user_model = get_user_model()
        cls.studies_user = user_model.objects.create_user(
            username="studies-user",
            password="password",
            role=user_model.Role.CONTRIBUTOR,
            department=cls.studies,
        )
        cls.research_user = user_model.objects.create_user(
            username="research-user",
            password="password",
            role=user_model.Role.CONTRIBUTOR,
            department=cls.research,
        )
        cls.secretary = user_model.objects.create_user(
            username="secretary",
            password="password",
            role=user_model.Role.DIRECTION_MANAGER,
            department=cls.secretariat,
        )
        cls.global_admin = user_model.objects.create_user(
            username="global-admin",
            password="password",
            role=user_model.Role.ADMIN,
        )
        cls.studies_plan = ActionPlan.objects.create(
            plan_year=cls.year,
            department=cls.studies,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        cls.research_plan = ActionPlan.objects.create(
            plan_year=cls.year,
            department=cls.research,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )
        cls.studies_item = ActionItem.objects.create(
            action_plan=cls.studies_plan,
            order=1,
            category=ActionItem.TrackingCategory.STUDENT_ENROLLMENT,
            objective="Finaliser les inscriptions",
            measure="Verifier les dossiers",
            progress_rate=40,
        )
        cls.research_item = ActionItem.objects.create(
            action_plan=cls.research_plan,
            order=1,
            category=ActionItem.TrackingCategory.RESEARCH_GRANT,
            objective="Financer le projet Atlas",
            measure="Valider le budget",
            budget_amount=250000,
            progress_rate=20,
        )

    def test_contributor_only_sees_own_department_actions(self):
        self.client.force_login(self.studies_user)

        response = self.client.get(reverse("actionplans:action-list"))

        self.assertContains(response, self.studies_item.objective)
        self.assertNotContains(response, self.research_item.objective)

    def test_contributor_creates_department_action_and_audit_event(self):
        self.client.force_login(self.studies_user)

        response = self.client.post(
            reverse("actionplans:action-create"),
            {
                "plan_year": self.year.pk,
                "plan_type": ActionPlan.PlanType.PROJECT,
                "category": ActionItem.TrackingCategory.ACADEMIC_CALENDAR,
                "objective": "Publier le calendrier academique",
                "measure": "Coordonner les dates des examens",
                "progress_rate": "10",
                "deadline": "2026-09-15",
                "indicator_label": "Calendrier publie",
                "indicator_unit": "publication",
                "indicator_target": "1",
                "indicator_achieved": "0",
            },
        )

        item = ActionItem.objects.get(objective="Publier le calendrier academique")
        self.assertRedirects(
            response,
            reverse("actionplans:action-detail", args=[item.pk]),
        )
        self.assertEqual(item.action_plan.department, self.studies)
        self.assertTrue(
            AuditEvent.objects.filter(
                action_item=item,
                event_type=AuditEvent.EventType.CREATED,
                actor=self.studies_user,
            ).exists()
        )

    def test_global_admin_has_read_only_department_record_access(self):
        self.client.force_login(self.global_admin)

        detail = self.client.get(
            reverse("actionplans:action-detail", args=[self.research_item.pk])
        )
        edit = self.client.get(
            reverse("actionplans:action-edit", args=[self.research_item.pk])
        )

        self.assertEqual(detail.status_code, 200)
        self.assertEqual(edit.status_code, 403)

    def test_approval_request_notifies_secretariat_and_can_be_approved(self):
        self.client.force_login(self.research_user)
        request_response = self.client.post(
            reverse("actionplans:request-approval", args=[self.research_item.pk]),
            {"reason": "Le budget depasse le seuil de la direction."},
        )
        approval = ApprovalRequest.objects.get(action_item=self.research_item)

        self.assertRedirects(
            request_response,
            reverse("actionplans:action-detail", args=[self.research_item.pk]),
        )
        self.assertTrue(
            Notification.objects.filter(recipient=self.secretary).exists()
        )

        self.client.force_login(self.secretary)
        review_response = self.client.post(
            reverse("actionplans:approval-review", args=[approval.pk]),
            {"decision": "approve", "comment": "Budget confirme."},
        )

        self.assertRedirects(review_response, reverse("actionplans:approval-queue"))
        approval.refresh_from_db()
        self.assertEqual(approval.status, ApprovalRequest.Status.APPROVED)
        self.assertEqual(approval.reviewed_by, self.secretary)
        self.assertTrue(
            Notification.objects.filter(recipient=self.research_user).exists()
        )

    def test_dashboard_uses_real_scoped_metrics(self):
        self.client.force_login(self.studies_user)

        response = self.client.get(reverse("dashboard:index"))

        self.assertContains(response, "Finaliser les inscriptions")
        self.assertContains(response, "40%")
        self.assertNotContains(response, "Financer le projet Atlas")

    def test_general_secretariat_manager_can_validate_cross_department_plan(self):
        self.research_plan.status = ActionPlan.Status.SUBMITTED
        self.research_plan.submitted_by = self.research_user
        self.research_plan.save(update_fields=["status", "submitted_by"])
        self.client.force_login(self.secretary)

        response = self.client.post(
            reverse("actionplans:plan-review", args=[self.research_plan.pk]),
            {"decision": "validate", "reason": ""},
        )

        self.assertRedirects(response, reverse("actionplans:approval-queue"))
        self.research_plan.refresh_from_db()
        self.assertEqual(self.research_plan.status, ActionPlan.Status.VALIDATED)
