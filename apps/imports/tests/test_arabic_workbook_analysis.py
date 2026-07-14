from pathlib import Path

from django.test import SimpleTestCase
from openpyxl import load_workbook


FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "arabic_action_plan.xlsx"
)


class ArabicWorkbookAnalysisTests(SimpleTestCase):
    def test_arabic_fixture_documents_expected_sheets_and_headers(self):
        workbook = load_workbook(FIXTURE_PATH)

        self.assertEqual(
            workbook.sheetnames,
            ["حصيلة N-1", "تتبع N", "مشروع N+1"],
        )
        self.assertEqual(
            [cell.value for cell in workbook["حصيلة N-1"][2]],
            [
                "الهدف",
                "التدبير",
                "التوقع",
                "الإنجاز",
                "نسبة التقدم",
                "الملاحظات",
                "المؤشر",
                "الوحدة",
                "القيمة المستهدفة",
                "الأجل",
            ],
        )

    def test_arabic_fixture_contains_rtl_and_arabic_number_cases(self):
        workbook = load_workbook(FIXTURE_PATH)
        sheet = workbook["تتبع N"]

        self.assertTrue(sheet.sheet_view.rightToLeft)
        self.assertEqual(str(next(iter(sheet.merged_cells.ranges))), "A3:A4")
        self.assertEqual(sheet["E3"].value, "٣٥٪")
