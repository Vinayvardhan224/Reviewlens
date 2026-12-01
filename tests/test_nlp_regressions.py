"""
NLP Regression & Accessibility Verification Suite for ReviewLens.
Covers explicit submission edge cases:
  1. 'no lag' is not negative.
  2. Curly apostrophes are normalized and negated accurately.
  3. 'No' parses cleanly as False in boolean parsing.
  4. Non-numeric rating in CSV API upload returns HTTP 400.
  5. 'Price drops' is NOT classified as Connectivity.
  6. No '+-' malformed signed numbers appear in summary or recommendation outputs.
  7. Rating-sentiment mismatch alone does not classify a review as spam.
  8. No review quote appears under two different aspects.
  9. Aspects with < 3 mentions never win aspect awards or comparison wins.
 10. URL consistency & accessibility basics (contrast ratios >= 4.5:1, alt text, non-color labels).
"""

import re
import unittest
from pathlib import Path
import pandas as pd
from fastapi.testclient import TestClient

from api import app
from modules.sentiment import analyze_text_sentiment
from modules.aspect_analysis import extract_aspects_from_sentence, analyze_reviews_aspects
from modules.recommendation import generate_category_recommendations
from modules.review_summary import generate_executive_summary, generate_markdown_dossier
from modules.comparison import compare_products
from modules.app_config import DEFAULT_APP_URL, DEFAULT_APK_URL
from components.theme import THEME_TOKENS
from reviewlens.pipeline import _safe_parse_bool, ReviewLensPipeline
from reviewlens.preprocessing.cleaner import clean_text
from reviewlens.spam_detector.detector import SpamDetector


def _relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _relative_luminance(fg_hex)
    l2 = _relative_luminance(bg_hex)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


class TestNLPRegressionsAndAccessibility(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def test_no_lag_is_not_negative(self):
        res = analyze_text_sentiment("Smooth performance with no lag at all.")
        self.assertNotEqual(res["label"], "NEGATIVE")
        self.assertGreaterEqual(res["compound"], 0.0)

        res_short = analyze_text_sentiment("no lag")
        self.assertNotEqual(res_short["label"], "NEGATIVE")
        self.assertGreater(res_short["compound"], 0.0)

    def test_curly_apostrophes_handled(self):
        cleaned = clean_text("I won\u2019t buy this again; it didn\u2019t charge.")
        self.assertIn("will not", cleaned)
        self.assertIn("did not", cleaned)

        sent = analyze_text_sentiment("I won\u2019t recommend this product.")
        self.assertEqual(sent["label"], "NEGATIVE")
        self.assertLess(sent["compound"], 0.0)

        pipe_res = ReviewLensPipeline().analyze_single("I didn\u2019t like the audio quality.")
        self.assertEqual(pipe_res.sentiment.label, "NEGATIVE")

    def test_no_parses_as_false(self):
        self.assertIs(_safe_parse_bool("No"), False)
        self.assertIs(_safe_parse_bool("no"), False)
        self.assertIs(_safe_parse_bool("False"), False)
        self.assertIs(_safe_parse_bool("Yes"), True)

    def test_non_numeric_rating_returns_400_in_api(self):
        csv_bytes = b"text,rating\nGreat sound quality and battery life.,not_a_number\n"
        resp = self.client.post(
            "/api/v1/upload-csv",
            files={"file": ("reviews.csv", csv_bytes, "text/csv")},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("non-numeric", resp.json()["detail"].lower())

    def test_price_drops_is_not_connectivity(self):
        aspects = extract_aspects_from_sentence(
            "Waiting for price drops during the festival sale.",
            category="Headphones",
        )
        self.assertNotIn("Connectivity", aspects)

        # Genuine connectivity drops still match
        conn_aspects = extract_aspects_from_sentence(
            "Bluetooth connection drops whenever I walk into another room.",
            category="Headphones",
        )
        self.assertIn("Connectivity", conn_aspects)

    def test_no_plus_minus_text_in_outputs(self):
        neg_summary = {
            "nss": -22.5,
            "csat_estimate": 38.0,
            "total_reviews": 12,
            "aspects": [
                {
                    "category": "Battery",
                    "mentions": 6,
                    "has_evidence": True,
                    "net_sentiment_score": -33.3,
                    "positive_quotes": [],
                    "negative_quotes": ["Battery drains super quickly."],
                }
            ],
        }
        prod = {
            "product_id": "neg-prod",
            "product_name": "Test Phone",
            "brand": "Brand",
            "category": "Smartphones",
            "price": 19999.0,
            "rating": 2.4,
        }
        exec_sum = generate_executive_summary(
            "Test Phone",
            neg_summary["aspects"],
            neg_summary["nss"],
            neg_summary["csat_estimate"],
            neg_summary["total_reviews"],
        )
        self.assertNotIn("+-", exec_sum["verdict"])
        self.assertNotIn("+-", exec_sum["sample_disclosure"])

        dossier = generate_markdown_dossier(prod, neg_summary["aspects"], neg_summary, exec_sum)
        self.assertNotIn("+-", dossier)

        recs = generate_category_recommendations([{"product": prod, "summary": neg_summary}], category="Smartphones")
        self.assertNotIn("+-", recs["best_overall"]["reason"])
        self.assertNotIn("+-", recs["best_budget"]["reason"])

    def test_mismatch_only_review_not_spam(self):
        detector = SpamDetector()
        res = detector.analyze(
            text="The screen cracked in two days and audio stopped working completely.",
            rating=5.0,
            sentiment_compound=-0.65,
        )
        self.assertTrue(res.has_mismatch)
        self.assertFalse(res.is_spam)

    def test_no_quote_appears_under_two_aspects(self):
        df = pd.DataFrame([
            {
                "review_id": "r1",
                "review_text": "The battery and display screen are both remarkably bright and awesome!",
                "review_rating": 5.0,
            },
            {
                "review_id": "r2",
                "review_text": "The battery and display screen failed miserably and look terrible.",
                "review_rating": 1.0,
            },
        ])
        res = analyze_reviews_aspects(df, category="Smartphones")
        seen_quotes = []
        for asp in res["aspects"]:
            seen_quotes.extend([q.lower() for q in asp.get("positive_quotes", [])])
            seen_quotes.extend([q.lower() for q in asp.get("negative_quotes", [])])

        self.assertEqual(
            len(seen_quotes),
            len(set(seen_quotes)),
            f"Duplicate quotes found across aspects: {seen_quotes}",
        )

    def test_fewer_than_three_mentions_never_wins_award_or_comparison(self):
        prod_a = {
            "product_id": "a", "product_name": "Alpha", "brand": "B1",
            "category": "Smartphones", "price": 30000.0, "rating": 4.4,
        }
        prod_b = {
            "product_id": "b", "product_name": "Beta", "brand": "B2",
            "category": "Smartphones", "price": 32000.0, "rating": 4.3,
        }
        sum_a = {
            "nss": 50.0, "csat_estimate": 75.0, "total_reviews": 20,
            "aspects": [
                {"category": "Camera", "mentions": 2, "net_sentiment_score": 100.0, "pos_pct": 100.0, "has_evidence": True},
                {"category": "Battery", "mentions": 2, "net_sentiment_score": 100.0, "pos_pct": 100.0, "has_evidence": True},
                {"category": "Performance", "mentions": 2, "net_sentiment_score": 100.0, "pos_pct": 100.0, "has_evidence": True},
            ],
        }
        sum_b = {
            "nss": 40.0, "csat_estimate": 70.0, "total_reviews": 20,
            "aspects": [
                {"category": "Camera", "mentions": 1, "net_sentiment_score": -100.0, "pos_pct": 0.0, "has_evidence": True},
                {"category": "Battery", "mentions": 1, "net_sentiment_score": -100.0, "pos_pct": 0.0, "has_evidence": True},
                {"category": "Performance", "mentions": 1, "net_sentiment_score": -100.0, "pos_pct": 0.0, "has_evidence": True},
            ],
        }

        recs = generate_category_recommendations(
            [{"product": prod_a, "summary": sum_a}, {"product": prod_b, "summary": sum_b}],
            category="Smartphones",
        )
        self.assertIsNone(recs["best_camera"]["product"])
        self.assertIsNone(recs["best_battery"]["product"])
        self.assertIsNone(recs["best_performance"]["product"])

        comp = compare_products([{"product": prod_a, "summary": sum_a}, {"product": prod_b, "summary": sum_b}])
        self.assertTrue(comp["is_valid"])
        for asp_row in comp["aspect_section"]["aspects"]:
            self.assertEqual(asp_row["winner"], "Not enough reviews")

    def test_theme_wcag_contrast_and_img_alt_and_urls(self):
        """Verifies >= 4.5:1 WCAG contrast on primary surfaces, img alt tags, and canonical URL alignment."""
        for bg_token in ("--bg", "--panel"):
            for fg_token in ("--text", "--muted", "--faint", "--accent", "--cyan", "--pos", "--neg", "--mixed"):
                ratio = _contrast_ratio(THEME_TOKENS[fg_token], THEME_TOKENS[bg_token])
                self.assertGreaterEqual(
                    ratio,
                    4.5,
                    f"WCAG AA contrast failed for {fg_token} ({THEME_TOKENS[fg_token]}) on {bg_token} ({THEME_TOKENS[bg_token]}): {ratio:.2f}:1",
                )

        root = Path(__file__).resolve().parent.parent
        for rel_path in ("app.py", "components/comparison_view.py", "components/product_card.py", "pwa/index.html"):
            src = (root / rel_path).read_text(encoding="utf-8")
            for match in re.finditer(r"<img\b[^>]*>", src):
                self.assertIn("alt=", match.group(0), f"Missing alt= on <img> in {rel_path}: {match.group(0)}")

        # Canonical URL check with pwa/config.js
        pwa_cfg = (root / "pwa" / "config.js").read_text(encoding="utf-8")
        self.assertIn(DEFAULT_APP_URL, pwa_cfg)
        self.assertEqual(DEFAULT_APP_URL, "https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app")
        self.assertIn("Vinayvardhan224/Reviewlens", DEFAULT_APK_URL)


if __name__ == "__main__":
    unittest.main()
