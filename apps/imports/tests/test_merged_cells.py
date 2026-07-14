from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase
from openpyxl import Workbook

from apps.imports.parser import parse_sheet


ARABIC_FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "arabic_action_plan.xlsx"
)


class MergedCellImportTests(SimpleTestCase):
    def test_imports_merged_arabic_objective_for_repeated_rows(self):
        parsed = parse_sheet(ARABIC_FIXTURE_PATH, "ar", "حصيلة N-1")

        self.assertEqual(parsed.rows[0].objective, "تحسين الخدمة")
        self.assertEqual(parsed.rows[1].objective, "تحسين الخدمة")
        self.assertEqual(parsed.rows[1].measure, "إجراء منجز ب")

    def test_carries_forward_blank_repeated_objective_cells(self):
        with TemporaryDirectory() as temporary_directory:
            workbook_path = Path(temporary_directory) / "repeated_objectives.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Bilan N-1"
            sheet.append(["Fixture"])
            sheet.append(
                [
                    "Objectif",
                    "Mesure",
                    "Prevision",
                    "Realisation",
                    "Taux avancement",
                    "Observations",
                    "Indicateur",
                    "Unite",
                    "Valeur cible",
                    "Echeance",
                ]
            )
            sheet.append(
                [
                    "Objectif partage",
                    "Mesure A",
                    "",
                    "Livree",
                    "100%",
                    "",
                    "",
                    "",
                    "",
                    "",
                ]
            )
            sheet.append(["", "Mesure B", "", "Livree", "90%", "", "", "", "", ""])
            workbook.save(workbook_path)

            parsed = parse_sheet(workbook_path, "fr", "Bilan N-1")

        self.assertEqual(parsed.rows[0].objective, "Objectif partage")
        self.assertEqual(parsed.rows[1].objective, "Objectif partage")
        self.assertEqual(parsed.rows[1].measure, "Mesure B")
