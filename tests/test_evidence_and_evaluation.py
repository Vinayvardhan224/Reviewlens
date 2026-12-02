"""
Unit and AppTest integration tests for Task 3 (Evaluation JSON parity & Aspect Evidence expanders).
"""

import json
import os
import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from components.evaluation_evidence import (
    load_evaluation_artifacts,
    compute_per_class_metrics,
    format_error_analysis_examples,
)
from modules.aspect_analysis import analyze_reviews_aspects
from modules.data_loader import get_reviews_for_product, get_product_by_id

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"

GUEST_USER = {
    "authenticated": True,
    "is_guest": True,
    "auth_method": "guest",
    "display_name": "Guest Explorer",
    "avatar_letter": "G",
    "tier": "Guest Explorer",
    "tier_badge": "Guest",
    "saved_comparisons": [],
    "custom_presets": {},
}


class TestEvidenceAndEvaluation(unittest.TestCase):

    def setUp(self):
        os.environ["TESTING"] = "1"
        os.environ["REVIEWLENS_DEMO_MODE"] = "0"

    def test_evaluation_page_numbers_equal_json_values(self):
        """Numbers rendered on Model Evaluation match results/*.json and error_analysis.csv exactly."""
        comp = json.loads((RESULTS_DIR / "model_comparison.json").read_text(encoding="utf-8"))
        spam = json.loads((RESULTS_DIR / "fake_review_metrics.json").read_text(encoding="utf-8"))
        art = load_evaluation_artifacts(RESULTS_DIR)

        self.assertEqual(art["comparison"]["vader"]["accuracy"], comp["vader"]["accuracy"])
        self.assertEqual(art["comparison"]["logistic_regression"]["macro_f1"], comp["logistic_regression"]["macro_f1"])
        self.assertEqual(art["spam"]["f1_score"], spam["f1_score"])

        err_10 = format_error_analysis_examples(art["error_df"], limit=10)
        self.assertEqual(len(err_10), 10)
        self.assertTrue(all(bool(str(r).strip()) for r in err_10["One-Line Reason"]))

        per_cls = compute_per_class_metrics(
            comp["logistic_regression"]["confusion_matrix"],
            ["Negative", "Neutral", "Positive"],
            comp["logistic_regression"]["class_f1"],
        )
        self.assertEqual(len(per_cls), 3)
        self.assertEqual(per_cls[0]["F1-Score"], f"{comp['logistic_regression']['class_f1']['negative']:.4f}")

        # Verify inside rendered Model Evaluation AppTest page
        at = AppTest.from_file(APP_PATH, default_timeout=60)
        at.session_state["user_profile"] = dict(GUEST_USER)
        at.session_state["nav_view"] = "📈 Model Evaluation & Benchmarks"
        at.session_state["sidebar_nav_radio"] = "📈 Model Evaluation & Benchmarks"
        at.session_state["intro_done"] = True
        at.run()
        self.assertFalse(at.exception)

        df_strings = " ".join(df.value.to_string() for df in at.dataframe)
        self.assertIn(comp["dataset_name"], df_strings)
        self.assertIn(spam["dataset_name"], df_strings)
        self.assertIn(f"{comp['vader']['accuracy'] * 100:.2f}%", df_strings)
        self.assertIn(f"{comp['logistic_regression']['macro_f1']:.4f}", df_strings)
        self.assertIn(f"{spam['f1_score']:.4f}", df_strings)
        self.assertIn("Limitations & Known Constraints", " ".join(m.value for m in at.markdown))

    def test_aspect_evidence_quotes_and_low_mention_warning(self):
        """Every mentioned aspect returns exact clause/review_id/date evidence and <3 mentions shows 'Not enough reviews'."""
        # Low-mention unit check (< 3 mentions)
        df_low = pd.DataFrame([
            {
                "review_id": "REV-LOW-1",
                "date": "2026-04-01",
                "review_text": "Battery backup is great all day.",
            }
        ])
        res = analyze_reviews_aspects(df_low, category="Smartphones")
        battery = next(a for a in res["aspects"] if a["category"] == "Battery")
        self.assertEqual(battery["mentions"], 1)
        self.assertTrue(battery["evidence_quotes"])
        self.assertEqual(battery["evidence_quotes"][0]["review_id"], "REV-LOW-1")
        self.assertEqual(battery["evidence_quotes"][0]["date"], "2026-04-01")
        self.assertIn("Battery", battery["evidence_quotes"][0]["clause"])

        # AppTest verification on Review Intelligence & Product Details
        prod = get_product_by_id("samsung-galaxy-s24-fe")
        revs = get_reviews_for_product("samsung-galaxy-s24-fe")
        expected_aspects = analyze_reviews_aspects(revs, category=prod.get("category"))["aspects"]

        for view in ("🔍 Review Intelligence", "📦 Product Details"):
            with self.subTest(view=view):
                at = AppTest.from_file(APP_PATH, default_timeout=60)
                at.session_state["user_profile"] = dict(GUEST_USER)
                at.session_state["nav_view"] = view
                at.session_state["sidebar_nav_radio"] = view
                at.session_state["selected_product_id"] = "samsung-galaxy-s24-fe"
                at.session_state["intro_done"] = True
                at.run()
                self.assertFalse(at.exception)

                ev_expanders = [e for e in at.expander if str(e.label).startswith("Evidence —")]
                self.assertEqual(len(ev_expanders), len(expected_aspects))
                for exp, asp in zip(ev_expanders, expected_aspects):
                    exp_md = " ".join(m.value for m in exp.markdown)
                    exp_cap = " ".join(c.value for c in exp.caption)
                    if asp["mentions"] < 3:
                        self.assertIn("Not enough reviews", exp_cap)
                    if asp["mentions"] > 0:
                        first_ev = asp["evidence_quotes"][0]
                        self.assertIn(first_ev["review_id"], exp_md)
                        self.assertIn(first_ev["date"], exp_md)


if __name__ == "__main__":
    unittest.main()
