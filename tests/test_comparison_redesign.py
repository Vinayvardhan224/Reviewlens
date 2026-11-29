"""
Unit tests for ReviewLens Shopper-Friendly Multi-Product Comparison Engine & View.
Verifies:
  1. Same-category enforcement: Refuses cross-category product comparisons with clear error.
  2. "Too close to call" verdict logic:
     - Tiny sample size (< 10 reviews)
     - Severe sample imbalance
     - Scores within 5.0 points (unless resolved by >= 15% price tie-breaker)
  3. Aspect >= 3 mentions rule:
     - Aspects with < 3 mentions marked "Not enough reviews" and excluded from aspect wins.
     - Aspects with >= 3 mentions ranked and awarded.
  4. 2 and 3 product comparisons:
     - compare_products handles 2 products and 3 products properly.
     - compare_two_products maintains backwards compatibility.
  5. Specification comparison with objective dimension ranking (price lower, battery/RAM higher).
  6. Comparison view renders without exceptions across all catalogue categories.
"""

import os
import unittest
from unittest import mock
import pandas as pd
import streamlit as st

from modules.comparison import (
    compare_products,
    compare_two_products,
    get_plain_sentiment_label,
    parse_objective_spec_value,
    is_objective_higher_better
)
from modules.data_loader import get_all_products, get_product_by_id, get_reviews_for_product
from components.comparison_view import render_comparison_view


class TestComparisonRedesign(unittest.TestCase):

    def setUp(self):
        os.environ["TESTING"] = "1"
        self.df_products = get_all_products()

    def test_same_category_enforcement(self):
        """Verifies that compare_products rejects products spanning different categories."""
        item_phone = {
            "product": {
                "product_id": "test-phone",
                "product_name": "Test Phone",
                "category": "Smartphones",
                "price": 50000.0,
                "rating": 4.5
            },
            "summary": {"nss": 40.0, "csat_estimate": 80.0, "total_reviews": 50, "aspects": []}
        }
        item_laptop = {
            "product": {
                "product_id": "test-laptop",
                "product_name": "Test Laptop",
                "category": "Laptops",
                "price": 80000.0,
                "rating": 4.4
            },
            "summary": {"nss": 45.0, "csat_estimate": 82.0, "total_reviews": 50, "aspects": []}
        }

        # Cross-category comparison must fail validation
        res = compare_products([item_phone, item_laptop])
        self.assertFalse(res["is_valid"])
        self.assertIn("same category", res["error"].lower())
        self.assertIn("Smartphones", res["error"])
        self.assertIn("Laptops", res["error"])

        # Matching category must succeed
        item_phone_2 = {
            "product": {
                "product_id": "test-phone-2",
                "product_name": "Test Phone 2",
                "category": "Smartphones",
                "price": 45000.0,
                "rating": 4.3
            },
            "summary": {"nss": 35.0, "csat_estimate": 75.0, "total_reviews": 50, "aspects": []}
        }
        res_ok = compare_products([item_phone, item_phone_2])
        self.assertTrue(res_ok["is_valid"])
        self.assertEqual(res_ok["category"], "Smartphones")

    def test_too_close_to_call_tiny_sample(self):
        """Verifies that sample size < 10 returns 'Too close to call' with honest explanation."""
        item1 = {
            "product": {"product_id": "p1", "product_name": "Phone Alpha", "category": "Smartphones", "price": 40000, "rating": 4.8},
            "summary": {"nss": 70.0, "csat_estimate": 90.0, "total_reviews": 8, "aspects": []}  # < 10
        }
        item2 = {
            "product": {"product_id": "p2", "product_name": "Phone Beta", "category": "Smartphones", "price": 40000, "rating": 4.0},
            "summary": {"nss": 20.0, "csat_estimate": 60.0, "total_reviews": 8, "aspects": []}  # < 10
        }
        res = compare_products([item1, item2])
        self.assertTrue(res["is_valid"])
        self.assertTrue(res["verdict"]["is_too_close"])
        self.assertEqual(res["verdict"]["title"], "Too close to call")
        self.assertIn("too small", res["verdict"]["reason"].lower())
        self.assertEqual(res["verdict"]["confidence_tier"], "Low")

    def test_too_close_to_call_near_equal_scores(self):
        """Verifies that score difference <= 5 points with comparable prices yields 'Too close to call'."""
        item1 = {
            "product": {"product_id": "p1", "product_name": "Phone Alpha", "category": "Smartphones", "price": 49000, "rating": 4.5},
            "summary": {"nss": 50.0, "csat_estimate": 78.0, "total_reviews": 60, "aspects": []}
        }
        item2 = {
            "product": {"product_id": "p2", "product_name": "Phone Beta", "category": "Smartphones", "price": 50000, "rating": 4.5},
            "summary": {"nss": 48.0, "csat_estimate": 77.0, "total_reviews": 60, "aspects": []}
        }
        res = compare_products([item1, item2])
        self.assertTrue(res["is_valid"])
        self.assertTrue(res["verdict"]["is_too_close"])
        self.assertEqual(res["verdict"]["title"], "Too close to call")
        self.assertIn("within", res["verdict"]["reason"].lower())

    def test_price_tie_breaker_when_explicitly_cheaper(self):
        """Verifies that a significant price difference (>= 15%) breaks a close score tie with clear disclosure."""
        item_cheap = {
            "product": {"product_id": "p1", "product_name": "Budget Pro", "category": "Smartphones", "price": 38000, "rating": 4.4},
            "summary": {"nss": 45.0, "csat_estimate": 75.0, "total_reviews": 80, "aspects": []}
        }
        item_expensive = {
            "product": {"product_id": "p2", "product_name": "Flagship X", "category": "Smartphones", "price": 55000, "rating": 4.5},
            "summary": {"nss": 46.0, "csat_estimate": 76.0, "total_reviews": 80, "aspects": []}
        }
        res = compare_products([item_cheap, item_expensive])
        self.assertTrue(res["is_valid"])
        self.assertFalse(res["verdict"]["is_too_close"])
        self.assertEqual(res["verdict"]["title"], "Best pick: Budget Pro")
        self.assertIn("significantly lower price", res["verdict"]["reason"].lower())
        self.assertIn("The catch:", res["verdict"]["the_catch"])

    def test_aspect_minimum_mentions_rule(self):
        """Verifies that aspects with < 3 mentions on any product are marked 'Not enough reviews' and not counted as wins."""
        aspect_low_mentions = [
            {"category": "Battery Life", "mentions": 2, "net_sentiment_score": 80.0, "pos_pct": 90.0},  # < 3
            {"category": "Display Quality", "mentions": 10, "net_sentiment_score": 60.0, "pos_pct": 75.0}  # >= 3
        ]
        aspect_high_mentions = [
            {"category": "Battery Life", "mentions": 15, "net_sentiment_score": 50.0, "pos_pct": 70.0},
            {"category": "Display Quality", "mentions": 12, "net_sentiment_score": 40.0, "pos_pct": 65.0}
        ]

        item1 = {
            "product": {"product_id": "p1", "product_name": "Alpha", "category": "Smartphones", "price": 50000, "rating": 4.5},
            "summary": {"nss": 50.0, "csat_estimate": 75.0, "total_reviews": 40, "aspects": aspect_low_mentions}
        }
        item2 = {
            "product": {"product_id": "p2", "product_name": "Beta", "category": "Smartphones", "price": 50000, "rating": 4.3},
            "summary": {"nss": 45.0, "csat_estimate": 70.0, "total_reviews": 40, "aspects": aspect_high_mentions}
        }

        res = compare_products([item1, item2])
        aspects = {a["category"]: a for a in res["aspect_section"]["aspects"]}

        # Battery Life must NOT be counted as a win because p1 had only 2 mentions
        battery_asp = aspects["Battery Life"]
        self.assertEqual(battery_asp["winner"], "Not enough reviews")
        self.assertFalse(battery_asp["is_counted"])

        # Display Quality has >= 3 mentions on both products, so p1 wins
        display_asp = aspects["Display Quality"]
        self.assertEqual(display_asp["winner"], "Alpha")
        self.assertTrue(display_asp["is_counted"])

        # Alpha should have 1 aspect win (Display), 0 for Battery
        self.assertEqual(res["aspect_section"]["wins"]["p1"], 1)
        self.assertEqual(res["aspect_section"]["wins"]["p2"], 0)
        self.assertEqual(res["aspect_section"]["undecided"], 1)
        self.assertIn("Alpha wins 1 aspect", res["aspect_section"]["summary_line"])
        self.assertIn("1 undecided", res["aspect_section"]["summary_line"])

    def test_compare_three_products(self):
        """Verifies compare_products works smoothly across 3 products."""
        prods = [
            {
                "product": {"product_id": f"p{i}", "product_name": f"Phone {i}", "category": "Smartphones", "price": 40000 + i * 5000, "rating": 4.0 + i * 0.2},
                "summary": {"nss": 20.0 + i * 15.0, "csat_estimate": 60.0 + i * 10.0, "total_reviews": 40, "aspects": []}
            }
            for i in range(1, 4)
        ]
        res = compare_products(prods)
        self.assertTrue(res["is_valid"])
        self.assertEqual(res["num_products"], 3)
        self.assertEqual(len(res["products"]), 3)
        self.assertEqual(res["verdict"]["title"], "Best pick: Phone 3")

    def test_compare_two_products_backwards_compatibility(self):
        """Verifies compare_two_products retains existing return dictionary shape."""
        prod_a = {"product_id": "p1", "product_name": "Phone A", "category": "Smartphones", "price": 50000, "rating": 4.6}
        prod_b = {"product_id": "p2", "product_name": "Phone B", "category": "Smartphones", "price": 45000, "rating": 4.2}
        sum_a = {"nss": 60.0, "csat_estimate": 85.0, "total_reviews": 50, "aspects": []}
        sum_b = {"nss": 30.0, "csat_estimate": 65.0, "total_reviews": 50, "aspects": []}

        legacy_res = compare_two_products(prod_a, sum_a, prod_b, sum_b)
        self.assertIn("product_a", legacy_res)
        self.assertIn("product_b", legacy_res)
        self.assertIn("overall_winner", legacy_res)
        self.assertIn("verdict_reason", legacy_res)
        self.assertIn("kpi_summary", legacy_res)
        self.assertIn("spec_comparison", legacy_res)
        self.assertIn("aspect_deltas", legacy_res)

    def test_objective_specification_logic(self):
        """Verifies objective dimension parsing (price lower is better; battery/RAM higher is better)."""
        self.assertFalse(is_objective_higher_better("Price"))
        self.assertFalse(is_objective_higher_better("Product Cost"))
        self.assertTrue(is_objective_higher_better("Battery (mAh)"))
        self.assertTrue(is_objective_higher_better("RAM (GB)"))
        self.assertTrue(is_objective_higher_better("Camera (MP)"))

        self.assertEqual(parse_objective_spec_value("Price", "₹79,999"), 79999.0)
        self.assertEqual(parse_objective_spec_value("Battery", "5000 mAh"), 5000.0)
        self.assertEqual(parse_objective_spec_value("RAM", "16 GB"), 16.0)
        self.assertEqual(parse_objective_spec_value("Storage", "1 TB"), 1024.0)

    def test_plain_sentiment_labels(self):
        """Verifies 5-level transparent consumer sentiment labels."""
        self.assertEqual(get_plain_sentiment_label(70.0, pos_pct=85.0), "Overwhelmingly positive")
        self.assertEqual(get_plain_sentiment_label(30.0, pos_pct=65.0), "Mostly positive")
        self.assertEqual(get_plain_sentiment_label(0.0, pos_pct=45.0), "Mixed feedback")
        self.assertEqual(get_plain_sentiment_label(-30.0, pos_pct=25.0), "Mostly negative")
        self.assertEqual(get_plain_sentiment_label(-70.0, pos_pct=10.0), "Overwhelmingly negative")

    def test_comparison_view_renders_for_all_categories(self):
        """Verifies that render_comparison_view executes without exceptions for all catalogue categories."""
        categories = list(self.df_products["category"].dropna().unique())
        self.assertGreater(len(categories), 0)

        for cat in categories:
            with self.subTest(category=cat):
                cat_prods = self.df_products[self.df_products["category"] == cat]
                pids = [p["product_id"] for _, p in cat_prods.iterrows()]
                st.session_state.clear()
                st.session_state["sel_comp_category"] = cat
                if len(pids) >= 2:
                    st.session_state["comp_p1"] = pids[0]
                    st.session_state["comp_p2"] = pids[1]
                    st.session_state["comp_p3"] = "None (Compare 2)"
                    tray = [pids[0], pids[1]]
                else:
                    tray = []

                # Should execute cleanly without raising unhandled exceptions
                try:
                    render_comparison_view(self.df_products, compare_tray=tray)
                except Exception as exc:
                    self.fail(f"render_comparison_view failed on category '{cat}': {exc}")


if __name__ == "__main__":
    unittest.main()
