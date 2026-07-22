from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext


class InterfaceTranslationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="interface-user",
            password="password",
        )
        self.client.force_login(self.user)

    def test_french_dashboard_navigation_and_labels_are_translated(self):
        response = self.client.get(
            reverse("dashboard:index"),
            HTTP_ACCEPT_LANGUAGE="fr",
        )

        self.assertContains(response, "Suivi institutionnel")
        self.assertContains(response, "Tableau de bord")
        self.assertContains(response, "Actions")

    def test_arabic_dashboard_navigation_and_labels_are_translated(self):
        response = self.client.get(
            reverse("dashboard:index"),
            HTTP_ACCEPT_LANGUAGE="ar",
        )

        self.assertContains(response, "التتبع المؤسساتي")
        self.assertContains(response, "لوحة القيادة")
        self.assertContains(response, "الإجراءات")

    def test_app_menu_labels_are_translated(self):
        with translation.override("fr"):
            self.assertEqual(gettext("Accounts"), "Comptes")
            self.assertEqual(gettext("Reports"), "Rapports")
            self.assertEqual(gettext("AI generation"), "Generation IA")
            self.assertEqual(gettext("Approval request"), "Demande d'approbation")
            self.assertEqual(gettext("Submitted by"), "Soumis par")
            self.assertEqual(gettext("Return reason"), "Motif du retour")
            self.assertEqual(gettext("Mark all as read"), "Tout marquer comme lu")
            self.assertEqual(gettext("Cancel request"), "Annuler la demande")
            self.assertEqual(
                gettext("Measure progress"),
                "Avancement de la mesure",
            )
            self.assertEqual(
                gettext("Add a custom field"),
                "Ajouter un champ personnalisé",
            )
            self.assertEqual(gettext("Close cycle"), "Clôturer le cycle")
            self.assertEqual(
                gettext("Please correct the following errors."),
                "Veuillez corriger les erreurs suivantes.",
            )

        with translation.override("ar"):
            self.assertEqual(gettext("Accounts"), "الحسابات")
            self.assertEqual(gettext("Reports"), "التقارير")
            self.assertEqual(gettext("AI generation"), "التوليد بالذكاء الاصطناعي")
            self.assertEqual(gettext("Approval request"), "طلب الموافقة")
            self.assertEqual(gettext("Submitted by"), "مقدم من")
            self.assertEqual(gettext("Return reason"), "سبب الإرجاع")
            self.assertEqual(gettext("Mark all as read"), "تعيين الكل كمقروء")
            self.assertEqual(gettext("Cancel request"), "إلغاء الطلب")
            self.assertEqual(gettext("Measure progress"), "تقدم الإجراء")
            self.assertEqual(gettext("Add a custom field"), "إضافة حقل مخصص")
            self.assertEqual(gettext("Close cycle"), "إغلاق الدورة")
            self.assertEqual(
                gettext("Please correct the following errors."),
                "يرجى تصحيح الأخطاء التالية.",
            )

    def test_sidebar_uses_logo_and_marks_dashboard_active(self):
        response = self.client.get(reverse("dashboard:index"))

        self.assertContains(response, 'src="/static/images/inau_logo.png"')
        self.assertContains(response, 'class="skip-link"')
        self.assertContains(response, 'class="topbar__context"')
        self.assertContains(response, "data-sidebar-toggle")
        self.assertContains(response, "dashboard/js/app.js")
        self.assertContains(
            response,
            'href="/" class="is-active" aria-current="page"',
        )

    def test_login_uses_institution_logo(self):
        self.client.logout()

        response = self.client.get(reverse("accounts:login"))

        self.assertContains(response, 'src="/static/images/inau_logo.png"')

    def test_login_summarizes_all_errors_and_marks_required_fields(self):
        self.client.logout()

        response = self.client.post(reverse("accounts:login"), {})

        self.assertContains(response, 'class="form-alert form-error-summary"')
        self.assertContains(response, 'href="#id_username"')
        self.assertContains(response, 'href="#id_password"')
        self.assertContains(response, 'class="required-marker"', count=2)
        self.assertContains(response, "data-form-error-summary")
        self.assertContains(
            response,
            "Vos saisies ont été conservées.",
        )

    def test_shared_shell_uses_breadcrumbs_and_custom_confirmation_dialog(self):
        response = self.client.get(reverse("dashboard:index"))
        script = (
            Path(settings.BASE_DIR)
            / "apps/dashboard/static/dashboard/js/app.js"
        ).read_text(encoding="utf-8")

        self.assertContains(response, 'class="breadcrumbs"')
        self.assertContains(response, 'id="confirmation-dialog"')
        self.assertNotIn("window.confirm", script)

    def test_sidebar_marks_nested_action_sections_active(self):
        actions = self.client.get(reverse("actionplans:action-list"))
        approvals = self.client.get(reverse("actionplans:approval-queue"))
        audit = self.client.get(reverse("actionplans:audit-log"))

        self.assertContains(
            actions,
            'href="/actions/" class="is-active" aria-current="page"',
        )
        self.assertContains(
            approvals,
            'href="/actions/approvals/" class="is-active" aria-current="page"',
        )
        self.assertContains(
            audit,
            'href="/actions/audit/" class="is-active" aria-current="page"',
        )
