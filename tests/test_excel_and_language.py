"""
Unit tests for Task 1 (CSV & Excel upload loader) and Task 3 (Non-English detection & filtering).
"""

import io
import unittest
from pathlib import Path
import pandas as pd

from modules.language_check import looks_non_english
from modules.spreadsheet_loader import load_reviews_table, get_excel_sheet_names
from modules.csv_analyzer import analyze_custom_reviews_csv

SAMPLE_XLSX = Path(__file__).resolve().parent.parent / "data" / "sample_reviews.xlsx"


class TestExcelUploadAndLanguageCheck(unittest.TestCase):

    def test_valid_xlsx_sample_file(self):
        """Sample Excel workbook loads cleanly and runs batch sentiment + aspect analysis."""
        self.assertTrue(SAMPLE_XLSX.exists(), "data/sample_reviews.xlsx must exist")
        df, summary = load_reviews_table(SAMPLE_XLSX)
        self.assertGreaterEqual(len(df), 25)
        self.assertEqual(summary["rows_used"], len(df))
        res = analyze_custom_reviews_csv(df, category="Smartphones", exclude_non_english=True)
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["kpis"]["total_reviews"], len(df))
        self.assertTrue(res["aspects"])

    def test_valid_csv_and_non_numeric_rating_coercion(self):
        """CSV loads cleanly and reports coerced non-numeric ratings without raising."""
        csv_bytes = (
            b"review_text,rating\n"
            b"Great battery life and bright screen,5.0\n"
            b"Camera is blurry indoors,five\n"
            b"   ,\n"
        )
        buf = io.BytesIO(csv_bytes)
        buf.name = "reviews.csv"
        df, summary = load_reviews_table(buf)
        self.assertEqual(summary["rows_read"], 3)
        self.assertEqual(summary["rows_used"], 2)
        self.assertEqual(summary["rows_skipped"], 1)
        self.assertEqual(summary["non_numeric_ratings_skipped"], 1)

    def test_empty_file_and_empty_sheet_errors(self):
        """Empty bytes, empty Excel sheet, and wrong file extension return friendly ValueErrors."""
        empty_buf = io.BytesIO(b"")
        empty_buf.name = "empty.xlsx"
        with self.assertRaises(ValueError):
            load_reviews_table(empty_buf)

        empty_sheet_buf = io.BytesIO()
        pd.DataFrame(columns=["review_text", "rating"]).to_excel(empty_sheet_buf, index=False, engine="openpyxl")
        empty_sheet_buf.seek(0)
        empty_sheet_buf.name = "empty_sheet.xlsx"
        with self.assertRaises(ValueError):
            load_reviews_table(empty_sheet_buf)

        bad_ext = io.BytesIO(b"hello")
        bad_ext.name = "notes.txt"
        with self.assertRaises(ValueError):
            load_reviews_table(bad_ext)

    def test_corrupt_file_and_missing_column(self):
        """Corrupt binary bytes and missing review text column raise friendly ValueErrors."""
        corrupt = io.BytesIO(b"\x00\xFF\xFE\xFDcorrupt-xlsx-bytes")
        corrupt.name = "corrupt.xlsx"
        with self.assertRaises(ValueError):
            load_reviews_table(corrupt)

        missing_col = io.BytesIO()
        pd.DataFrame({"title": ["Phone A"], "stars": [5]}).to_excel(missing_col, index=False, engine="openpyxl")
        missing_col.seek(0)
        missing_col.name = "bad_cols.xlsx"
        with self.assertRaises(ValueError) as ctx:
            load_reviews_table(missing_col)
        self.assertIn("review_text", str(ctx.exception))

    def test_multiple_sheets_selection(self):
        """Multi-sheet Excel workbooks enumerate sheets and allow selecting a specific sheet."""
        wb_buf = io.BytesIO()
        with pd.ExcelWriter(wb_buf, engine="openpyxl") as writer:
            pd.DataFrame({"review_text": ["Sheet one great battery"], "rating": [5]}).to_excel(
                writer, sheet_name="Summary", index=False
            )
            pd.DataFrame({"review_text": ["Sheet two weak camera"], "rating": [2]}).to_excel(
                writer, sheet_name="Reviews", index=False
            )
        wb_buf.seek(0)
        wb_buf.name = "multi.xlsx"

        sheets = get_excel_sheet_names(wb_buf)
        self.assertEqual(sheets, ["Summary", "Reviews"])
        df_two, _ = load_reviews_table(wb_buf, sheet_name="Reviews")
        self.assertIn("Sheet two weak camera", df_two["review_text"].tolist())

    def test_looks_non_english_languages_and_short_inputs(self):
        """Detects Devanagari Hindi, Romanised Hindi, Spanish, Arabic, Chinese; spares English, short, and empty."""
        self.assertTrue(looks_non_english("यह फोन बहुत अच्छा है लेकिन कैमरा खराब है"))
        self.assertTrue(looks_non_english("Battery bahut accha hai lekin camera thoda bekar hai"))
        self.assertTrue(looks_non_english("La batería es muy buena pero la cámara es terrible"))
        self.assertTrue(looks_non_english("هذا الهاتف رائع جدا والبطارية ممتازة"))
        self.assertTrue(looks_non_english("电池续航很好，但相机在弱光下表现很差"))

        self.assertFalse(looks_non_english("The battery life is great, and there is no lag at all."))
        self.assertFalse(looks_non_english("Good"))
        self.assertFalse(looks_non_english("No lag"))
        self.assertFalse(looks_non_english(""))
        self.assertFalse(looks_non_english("12345 !!!"))

    def test_batch_analyzer_excludes_non_english_by_flag(self):
        """Flagged non-English reviews are counted and excluded when exclude_non_english=True."""
        df = pd.DataFrame({
            "review_text": [
                "Outstanding display and battery endurance.",
                "यह फोन बहुत अच्छा है और बैटरी शानदार है",
                "Battery bahut accha hai lekin camera bekar hai",
            ],
            "rating": [5.0, 5.0, 3.0],
        })
        excluded = analyze_custom_reviews_csv(df, category="Smartphones", exclude_non_english=True)
        self.assertEqual(excluded["non_english_count"], 2)
        self.assertTrue(excluded["non_english_excluded"])
        self.assertEqual(excluded["kpis"]["total_reviews"], 1)

        included = analyze_custom_reviews_csv(df, category="Smartphones", exclude_non_english=False)
        self.assertEqual(included["non_english_count"], 2)
        self.assertFalse(included["non_english_excluded"])
        self.assertEqual(included["kpis"]["total_reviews"], 3)


if __name__ == "__main__":
    unittest.main()
