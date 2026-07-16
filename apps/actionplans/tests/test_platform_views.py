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

    def test_action_register_paginates_large_department_workspaces(self):
        ActionItem.objects.bulk_create(
            [
                ActionItem(
                    action_plan=self.studies_plan,
                    order=index + 2,
                    objective=f"Action paginee {index + 1}",
                    measure="Mesure paginee",
                    progress_rate=10,
                )
                for index in range(30)
            ]
        )
        self.client.force_login(self.studies_user)

        first_page = self.client.get(reverse("actionplans:action-list"))
        second_page = self.client.get(
            reverse("actionplans:action-list"),
            {"page": 2},
        )

        self.assertEqual(first_page.context["page_obj"].paginator.count, 31)
        self.assertContains(first_page, "Action paginee 1")
        self.assertNotContains(first_page, "Action paginee 30")
        self.assertContains(second_page, "Action paginee 30")

    def test_contributor_can_create_current_year_action(self):
        self.client.force_login(self.studies_user)

        response = self.client.post(
            reverse("actionplans:action-create"),
            {
                "reference_year": self.year.current_year,
                "plan_type": ActionPlan.PlanType.ADVANCEMENT,
                "category": ActionItem.TrackingCategory.ACADEMIC_CALENDAR,
                "objective": "Suivre le calendrier academique 2026",
                "measure": "Mettre a jour les principales echeances",
                "progress_rate": "25",
            },
        )

        item = ActionItem.objects.get(objective="Suivre le calendrier academique 2026")
        self.assertRedirects(
            response,
            reverse("actionplans:action-detail", args=[item.pk]),
        )
        self.assertEqual(item.action_plan.plan_type, ActionPlan.PlanType.ADVANCEMENT)
        self.assertEqual(item.action_plan.expected_calendar_year, 2026)

    def test_contributor_can_create_next_year_action_and_audit_event(self):
        self.client.force_login(self.studies_user)

        response = self.client.post(
            reverse("actionplans:action-create"),
            {
                "reference_year": self.year.current_year,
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
        self.assertEqual(item.action_plan.expected_calendar_year, 2027)
        self.assertTrue(
            AuditEvent.objects.filter(
                action_item=item,
                event_type=AuditEvent.EventType.CREATED,
                actor=self.studies_user,
            ).exists()
        )

    def test_contributor_can_modify_previous_year_action(self):
        previous_plan = ActionPlan.objects.create(
            plan_year=self.year,
            department=self.studies,
            plan_type=ActionPlan.PlanType.BILAN,
        )
        previous_item = ActionItem.objects.create(
            action_plan=previous_plan,
            order=1,
            category=ActionItem.TrackingCategory.ACADEMIC_CALENDAR,
            objective="Cloturer le calendrier academique 2025",
            measure="Archiver les echeances realisees",
            realization="Calendrier cloture",
            progress_rate=80,
        )
        self.client.force_login(self.studies_user)

        edit_page = self.client.get(
            reverse("actionplans:action-edit", args=[previous_item.pk])
        )
        response = self.client.post(
            reverse("actionplans:action-edit", args=[previous_item.pk]),
            {
                "category": ActionItem.TrackingCategory.ACADEMIC_CALENDAR,
                "objective": "Cloturer le calendrier academique 2025",
                "measure": "Archiver et verifier toutes les echeances",
                "realization": "Calendrier cloture et archive",
                "progress_rate": "100",
            },
        )

        self.assertEqual(edit_page.status_code, 200)
        self.assertEqual(
            edit_page.context["form"]["reference_year"].value(),
            self.year.current_year,
        )
        self.assertEqual(
            edit_page.context["form"]["plan_type"].value(),
            ActionPlan.PlanType.BILAN,
        )
        self.assertRedirects(
            response,
            reverse("actionplans:action-detail", args=[previous_item.pk]),
        )
        previous_item.refresh_from_db()
        self.assertEqual(previous_item.action_plan.expected_calendar_year, 2025)
        self.assertEqual(previous_item.progress_rate, 100)
        self.assertEqual(
            previous_item.realization,
            "Calendrier cloture et archive",
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                action_item=previous_item,
                event_type=AuditEvent.EventType.UPDATED,
                actor=self.studies_user,
            ).exists()
        )

    def test_action_register_switches_between_previous_current_and_next_year(self):
        previous_plan = ActionPlan.objects.create(
            plan_year=self.year,
            department=self.studies,
            plan_type=ActionPlan.PlanType.BILAN,
        )
        next_plan = ActionPlan.objects.create(
            plan_year=self.year,
            department=self.studies,
            plan_type=ActionPlan.PlanType.PROJECT,
        )
        previous_item = ActionItem.objects.create(
            action_plan=previous_plan,
            order=1,
            objective="Cloturer les inscriptions 2025",
            measure="Archiver les dossiers",
            progress_rate=100,
        )
        next_item = ActionItem.objects.create(
            action_plan=next_plan,
            order=1,
            objective="Preparer les inscriptions 2027",
            measure="Planifier la campagne",
            progress_rate=0,
        )
        self.client.force_login(self.studies_user)

        all_periods_response = self.client.get(reverse("actionplans:action-list"))
        current_response = self.client.get(
            reverse("actionplans:action-list"),
            {"cycle": self.year.pk, "period": ActionPlan.PlanType.ADVANCEMENT},
        )
        previous_response = self.client.get(
            reverse("actionplans:action-list"),
            {"cycle": self.year.pk, "period": ActionPlan.PlanType.BILAN},
        )
        next_response = self.client.get(
            reverse("actionplans:action-list"),
            {"cycle": self.year.pk, "period": ActionPlan.PlanType.PROJECT},
        )

        self.assertContains(all_periods_response, self.studies_item.objective)
        self.assertContains(all_periods_response, previous_item.objective)
        self.assertContains(all_periods_response, next_item.objective)
        self.assertContains(all_periods_response, 'value="ALL" aria-pressed="true"')
        self.assertContains(current_response, self.studies_item.objective)
        self.assertContains(current_response, 'class="period-button is-selected"')
        self.assertContains(current_response, 'type="submit" name="period"')
        self.assertNotContains(current_response, previous_item.objective)
        self.assertNotContains(current_response, next_item.objective)
        self.assertContains(previous_response, previous_item.objective)
        self.assertContains(previous_response, "2025")
        self.assertNotContains(previous_response, self.studies_item.objective)
        self.assertContains(next_response, next_item.objective)
        self.assertContains(next_response, "2027")
        self.assertNotContains(next_response, self.studies_item.objective)

    def test_validated_next_year_action_is_visible_in_default_register(self):
        next_plan = ActionPlan.objects.create(
            plan_year=self.year,
            department=self.research,
            plan_type=ActionPlan.PlanType.PROJECT,
            status=ActionPlan.Status.VALIDATED,
        )
        next_item = ActionItem.objects.create(
            action_plan=next_plan,
            order=1,
            category=ActionItem.TrackingCategory.RESEARCH_MILESTONE,
            objective="Preparer le programme de recherche 2027",
            measure="Valider les jalons scientifiques",
            progress_rate=0,
        )
        self.client.force_login(self.research_user)

        response = self.client.get(reverse("actionplans:action-list"))

        self.assertEqual(response.context["selected_period"], "ALL")
        self.assertContains(response, next_item.objective)
        self.assertIn(next_item, list(response.context["items"]))

    def test_new_action_link_preselects_cycle_and_action_year(self):
        self.client.force_login(self.studies_user)

        response = self.client.get(
            reverse("actionplans:action-create"),
            {
                "reference_year": self.year.current_year,
                "plan_type": ActionPlan.PlanType.BILAN,
            },
        )

        form = response.context["form"]
        self.assertEqual(form["reference_year"].value(), str(self.year.current_year))
        self.assertEqual(form["plan_type"].value(), ActionPlan.PlanType.BILAN)
        self.assertEqual(
            [option["year"] for option in response.context["period_options"]],
            [2025, 2026, 2027],
        )
        self.assertContains(response, "Bilan")
        self.assertContains(response, "Suivi en cours")
        self.assertNotContains(response, "N - 1")
        self.assertNotContains(response, "N + 1")

    def test_contributor_can_create_action_for_a_future_reference_year(self):
        self.client.force_login(self.studies_user)

        response = self.client.post(
            reverse("actionplans:action-create"),
            {
                "reference_year": 2032,
                "plan_type": ActionPlan.PlanType.ADVANCEMENT,
                "category": ActionItem.TrackingCategory.ACADEMIC_CALENDAR,
                "objective": "Preparer le calendrier 2032",
                "measure": "Programmer les principales echeances",
                "progress_rate": "0",
            },
        )

        item = ActionItem.objects.get(objective="Preparer le calendrier 2032")
        self.assertRedirects(
            response,
            reverse("actionplans:action-detail", args=[item.pk]),
        )
        self.assertEqual(item.action_plan.plan_year.current_year, 2032)
        self.assertEqual(item.action_plan.expected_calendar_year, 2032)
        self.assertTrue(
            PlanYear.objects.filter(current_year=2032, active=True, closed=False).exists()
        )

    def test_contributor_cannot_add_action_to_a_closed_reference_year(self):
        PlanYear.objects.create(current_year=2031, active=False, closed=True)
        self.client.force_login(self.studies_user)

        response = self.client.post(
            reverse("actionplans:action-create"),
            {
                "reference_year": 2031,
                "plan_type": ActionPlan.PlanType.ADVANCEMENT,
                "category": ActionItem.TrackingCategory.ACADEMIC_CALENDAR,
                "objective": "Action interdite",
                "measure": "Ne doit pas etre creee",
                "progress_rate": "0",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "clôturée")
        self.assertFalse(ActionItem.objects.filter(objective="Action interdite").exists())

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

    def test_audit_history_can_be_searched(self):
        AuditEvent.objects.create(
            actor=self.studies_user,
            department=self.studies,
            action_item=self.studies_item,
            action_plan=self.studies_plan,
            event_type=AuditEvent.EventType.UPDATED,
            description="Mise a jour calendrier unique",
        )
        AuditEvent.objects.create(
            actor=self.studies_user,
            department=self.studies,
            action_item=self.studies_item,
            action_plan=self.studies_plan,
            event_type=AuditEvent.EventType.CREATED,
            description="Creation sans correspondance",
        )
        self.client.force_login(self.studies_user)

        response = self.client.get(
            reverse("actionplans:audit-log"),
            {"q": "calendrier unique"},
        )

        self.assertContains(response, "Mise a jour calendrier unique")
        self.assertNotContains(response, "Creation sans correspondance")

    def test_plan_submission_returns_to_its_selected_period(self):
        self.client.force_login(self.studies_user)

        response = self.client.post(
            reverse("actionplans:plan-submit", args=[self.studies_plan.pk]),
        )

        self.assertRedirects(
            response,
            f"{reverse('actionplans:action-list')}?cycle={self.year.pk}"
            f"&period={ActionPlan.PlanType.ADVANCEMENT}",
        )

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
