from pathlib import Path

from django.test import SimpleTestCase
from openpyxl import load_workbook


FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "french_action_plan.xlsx"
)


class FrenchWorkbookAnalysisTests(SimpleTestCase):
    def test_french_fixture_documents_expected_sheets_and_headers(self):
        workbook = load_workbook(FIXTURE_PATH)

        self.assertEqual(
            workbook.sheetnames,
            ["Bilan N-1", "Avancement N", "Projet N+1"],
        )
        self.assertEqual(
            [cell.value for cell in workbook["Bilan N-1"][2]],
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
            ],
        )

    def test_french_fixture_contains_representative_irregularities(self):
        workbook = load_workbook(FIXTURE_PATH)
        sheet = workbook["Bilan N-1"]

        self.assertEqual(str(next(iter(sheet.merged_cells.ranges))), "A3:A4")
        self.assertEqual(sheet["E3"].value, "100%")
        self.assertEqual(sheet["E6"].value, "=AVERAGE(E3:E5)")
