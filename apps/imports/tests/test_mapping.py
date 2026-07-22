from django.test import SimpleTestCase

from apps.actionplans.models import ActionPlan
from apps.imports.mapping import (
    MAPPING_VERSION,
    WORKBOOK_MAPPINGS,
    get_sheet_mapping,
)


class WorkbookMappingTests(SimpleTestCase):
    def test_mapping_is_versioned(self):
        self.assertEqual(MAPPING_VERSION, "2026.09")

    def test_french_sheets_map_to_plan_types(self):
        self.assertEqual(
            get_sheet_mapping("fr", "Bilan N-1").plan_type,
            ActionPlan.PlanType.BILAN,
        )
        self.assertEqual(
            get_sheet_mapping("fr", "Avancement N").plan_type,
            ActionPlan.PlanType.ADVANCEMENT,
        )
        self.assertEqual(
            get_sheet_mapping("fr", "Projet N+1").plan_type,
            ActionPlan.PlanType.PROJECT,
        )

    def test_arabic_sheets_map_to_plan_types(self):
        self.assertEqual(
            get_sheet_mapping("ar", "حصيلة N-1").plan_type,
            ActionPlan.PlanType.BILAN,
        )
        self.assertEqual(
            get_sheet_mapping("ar", "تتبع N").plan_type,
            ActionPlan.PlanType.ADVANCEMENT,
        )
        self.assertEqual(
            get_sheet_mapping("ar", "مشروع N+1").plan_type,
            ActionPlan.PlanType.PROJECT,
        )

    def test_columns_map_to_domain_targets(self):
        for mappings in WORKBOOK_MAPPINGS.values():
            for mapping in mappings:
                targets = [column.target for column in mapping.columns]
                self.assertEqual(
                    targets,
                    [
                        "objective",
                        "measure",
                        "description",
                        "forecast",
                        "realization",
                        "progress_rate",
                        "observations",
                        "indicator.label",
                        "indicator.unit",
                        "indicator.target_value",
                        "deadline",
                    ],
                )

    def test_required_headers_depend_on_plan_type(self):
        bilan = get_sheet_mapping("fr", "Bilan N-1")
        advancement = get_sheet_mapping("fr", "Avancement N")
        project = get_sheet_mapping("fr", "Projet N+1")

        self.assertIn("Realisation", bilan.required_headers)
        self.assertIn("Taux avancement", advancement.required_headers)
        self.assertIn("Prevision", project.required_headers)
        self.assertIn("Indicateur", project.required_headers)
