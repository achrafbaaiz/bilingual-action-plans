from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.actionplans.models import ActionItem, PlanYear
from apps.departments.models import Department


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "french_action_plan.xlsx"


class WorkbookImportViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.STUDIES,
            name_fr="Direction des Etudes",
            name_ar="مديرية الدراسات",
        )
        cls.year = PlanYear.objects.create(current_year=2026)
        user_model = get_user_model()
        cls.manager = user_model.objects.create_user(
            username="studies-manager",
            password="password",
            role=user_model.Role.DIRECTION_MANAGER,
            department=cls.department,
        )
        cls.contributor = user_model.objects.create_user(
            username="studies-contributor",
            password="password",
            role=user_model.Role.CONTRIBUTOR,
            department=cls.department,
        )

    def upload(self):
        return SimpleUploadedFile(
            "action-plan.xlsx",
            FIXTURE.read_bytes(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    def test_manager_can_validate_without_persisting_then_import(self):
        self.client.force_login(self.manager)
        data = {
            "language": "fr",
            "sheet_name": "Avancement N",
            "plan_year": self.year.pk,
        }

        validation = self.client.post(
            reverse("imports:workbook-import"),
            {**data, "workbook": self.upload(), "action": "validate"},
        )
        self.assertEqual(validation.status_code, 200)
        self.assertContains(validation, "Validation reussie")
        self.assertEqual(ActionItem.objects.count(), 0)

        imported = self.client.post(
            reverse("imports:workbook-import"),
            {**data, "workbook": self.upload(), "action": "import"},
        )
        self.assertEqual(imported.status_code, 200)
        self.assertGreater(ActionItem.objects.count(), 0)
        self.assertEqual(
            set(
                ActionItem.objects.values_list(
                    "action_plan__department_id",
                    flat=True,
                )
            ),
            {self.department.pk},
        )

    def test_contributor_cannot_open_import_workspace(self):
        self.client.force_login(self.contributor)

        response = self.client.get(reverse("imports:workbook-import"))

        self.assertEqual(response.status_code, 403)

    def test_import_form_summarizes_all_required_field_errors(self):
        self.client.force_login(self.manager)

        response = self.client.post(reverse("imports:workbook-import"), {})

        form = response.context["form"]
        self.assertTrue(
            {"workbook", "language", "sheet_name", "plan_year"} <= set(form.errors)
        )
        self.assertContains(response, 'class="form-alert form-error-summary"')
        for field_name in ("workbook", "language", "sheet_name", "plan_year"):
            self.assertContains(response, f'href="#id_{field_name}"')
        self.assertContains(response, 'class="required-marker"')

    def test_application_admin_must_select_the_destination_department(self):
        admin = get_user_model().objects.create_user(
            username="import-admin",
            password="password",
            role=get_user_model().Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse("imports:workbook-import"),
            {
                "workbook": self.upload(),
                "language": "fr",
                "sheet_name": "Avancement N",
                "plan_year": self.year.pk,
            },
        )

        self.assertIn("department", response.context["form"].errors)
        self.assertContains(response, 'href="#id_department"')
        self.assertContains(
            response,
            "Sélectionnez la direction de destination.",
        )
