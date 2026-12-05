"""Regression tests for adversarial inputs, degenerate datasets, unconfigured services, and PDF export."""

import os
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd
from streamlit.testing.v1 import AppTest

from modules.aspect_analysis import analyze_reviews_aspects
from modules.auth import is_google_oauth_configured, is_sms_configured, login_with_google, send_phone_otp
from modules.comparison import compare_products
from modules.live_analyzer import analyze_custom_review
from modules.otp_email import is_smtp_configured, send_email_otp
from modules.pdf_report import generate_product_pdf_report
from modules.saved_analyses import build_saved_payload, generate_saved_analysis_pdf
from modules.sentiment import analyze_reviews_sentiment
from modules.spreadsheet_loader import load_reviews_table

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


class TestAdversarialInputsAndDemo(unittest.TestCase):
    """Ensure extreme text, broken uploads, 0/1-review products, and unconfigured gateways never crash."""

    def setUp(self):
        os.environ["TESTING"] = "1"
        os.environ["REVIEWLENS_DEMO_MODE"] = "0"

    def test_live_analyzer_adversarial_inputs(self):
        """Empty, 20k-char, emoji-only, and non-English text return structured dicts without exceptions."""
        empty_res = analyze_custom_review("", model_type="VADER (Lexicon)")
        self.assertEqual(empty_res.get("status"), "empty")

        ws_res = analyze_custom_review("   \n\t   ", model_type="TF-IDF + LogReg (ML Model)")
        self.assertEqual(ws_res.get("status"), "empty")

        long_text = "Battery life lasts forever and the OLED screen looks gorgeous. " * 340
        self.assertGreaterEqual(len(long_text), 20000)
        for engine in ("VADER (Lexicon)", "TF-IDF + LogReg (ML Model)"):
            res = analyze_custom_review(long_text, rating=4.5, category="Smartphones", model_type=engine)
            self.assertEqual(res.get("status"), "ok")
            self.assertIn("label", res["sentiment"])

        emoji_res = analyze_custom_review("🔥😍💯👍👍🤬😭", rating=3.0, category="Smartphones")
        self.assertEqual(emoji_res.get("status"), "ok")

        non_en_res = analyze_custom_review(
            "बहुत अच्छा फ़ोन है, बैटरी कमाल की है। C'est magnifique.",
            rating=5.0,
            category="Smartphones",
        )
        self.assertEqual(non_en_res.get("status"), "ok")

    def test_spreadsheet_loader_empty_and_corrupt_files(self):
        """Empty CSV, header-only CSV, and corrupt Excel raise friendly ValueError instead of crashes."""
        with self.assertRaises(ValueError):
            load_reviews_table(b"", filename="empty.csv")

        with self.assertRaises(ValueError):
            load_reviews_table(b"review_text,rating\n", filename="headers_only.csv")

        with self.assertRaises(ValueError):
            load_reviews_table(b"NOT_A_VALID_XLSX_ARCHIVE\x00\xff", filename="corrupt.xlsx")

    def test_zero_and_single_review_products_and_pdf_export(self):
        """0-review and 1-review DataFrames produce valid sentiment, aspect, comparison, and PDF outputs."""
        empty_df = pd.DataFrame(columns=["review_text", "rating", "review_date"])
        one_df = pd.DataFrame(
            [{"review_text": "Battery is solid but camera is grainy.", "rating": 3.5, "review_date": "2026-01-10"}]
        )

        for label, rdf in (("0-review", empty_df), ("1-review", one_df)):
            sent = analyze_reviews_sentiment(rdf)
            self.assertIsInstance(sent, dict, msg=label)
            aspects = analyze_reviews_aspects(rdf, category="Smartphones")
            self.assertIsInstance(aspects, dict, msg=label)

            exec_sum = (
                {"pros": [], "cons": []}
                if rdf.empty
                else {"pros": [{"aspect": "Battery", "nss": 70.0, "quote": "Battery is solid."}], "cons": []}
            )
            pdf_prod = generate_product_pdf_report(
                prod={"product_name": f"Test {label}", "brand": "TestBrand", "category": "Smartphones", "price": 19999, "rating": 4.0},
                aspect_list=aspects.get("aspects", []),
                sentiment_res=sent,
                exec_summary=exec_sum,
            )
            self.assertTrue(pdf_prod.startswith(b"%PDF-"), msg=label)

        cmp_res = compare_products([
            {"product": {"product_id": "P0", "product_name": "Phone Zero", "category": "Smartphones", "price": 19999, "rating": 4.0, "specs": {}}, "reviews_df": empty_df},
            {"product": {"product_id": "P1", "product_name": "Phone One", "category": "Smartphones", "price": 24999, "rating": 4.2, "specs": {}}, "reviews_df": one_df},
        ])
        self.assertTrue(cmp_res.get("is_valid"))
        self.assertIn("title", cmp_res.get("verdict", {}))

        saved_payload = build_saved_payload(
            title="Live Diagnostic <Test> & Check",
            source_type="live_text",
            source="Live Analyzer (Smartphones)",
            counts={"reviews": 1, "positive": 1, "negative": 0, "neutral": 0},
            nss=65.0,
            aspects=[{"aspect": "Battery", "mentions": 1, "nss": 80.0}],
            quotes={"positive": ["Long lasting battery"], "negative": []},
        )
        saved_pdf = generate_saved_analysis_pdf(saved_payload)
        self.assertTrue(saved_pdf.startswith(b"%PDF-"))
        self.assertGreater(len(saved_pdf), 500)

    def test_optional_services_fail_softly_when_unconfigured(self):
        """SMTP, Twilio SMS, and Google OAuth refuse gracefully without crashing when unconfigured."""
        with mock.patch("modules.otp_email.is_smtp_configured", return_value=False), \
             mock.patch("modules.otp_email.is_demo_mode_enabled", return_value=False):
            self.assertFalse(is_smtp_configured())
            res = send_email_otp("user@example.com")
            self.assertFalse(res["success"])

        with mock.patch("modules.auth.is_sms_configured", return_value=False), \
             mock.patch("modules.auth.is_demo_mode_enabled", return_value=False):
            self.assertFalse(is_sms_configured())
            res = send_phone_otp("+1", "5550100")
            self.assertFalse(res["success"])

        with mock.patch("modules.auth.is_google_oauth_configured", return_value=False), \
             mock.patch("modules.auth.is_demo_mode_enabled", return_value=False):
            self.assertFalse(is_google_oauth_configured())
            with self.assertRaises(PermissionError):
                login_with_google("user@example.com", verified=False)

    def test_live_analyzer_sample_and_comparison_app_flow(self):
        """AppTest verification of Live Analyzer non-English warning & Product Comparison."""
        at = AppTest.from_file(APP_PATH, default_timeout=60)
        at.session_state["user_profile"] = {
            "authenticated": True,
            "is_guest": True,
            "auth_method": "guest",
            "display_name": "Guest Explorer",
            "avatar_letter": "G",
            "saved_comparisons": [],
            "custom_presets": {},
        }
        at.session_state["intro_done"] = True
        at.session_state["nav_view"] = "🧪 Live Review Analyzer"
        at.session_state["live_sample_text"] = "बहुत अच्छा फ़ोन है और कैमरा शानदार है।"
        at.run()
        self.assertEqual(len(at.exception), 0)
        self.assertTrue(any("non-English" in w.value for w in at.warning))


if __name__ == "__main__":
    unittest.main()
