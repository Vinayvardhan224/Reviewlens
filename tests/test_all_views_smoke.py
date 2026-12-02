"""
Comprehensive AppTest Smoke & Failure-Handling Suite for ReviewLens.
Verifies:
  1. Every navigation view renders with zero exceptions and zero st.error for both
     (a) guest sessions and (b) signed-in member sessions.
  2. Product Comparison supports 2 and 3 products in the same category and cleanly
     refuses mixed-category comparison.
  3. Logged-out landing renders exactly one login form per run with no duplicate widget keys.
  4. Missing products.csv, empty reviews.csv, and a product with 0 reviews render
     friendly messages with zero unhandled tracebacks.
"""

import os
import re
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd
from streamlit.testing.v1 import AppTest

from modules.navigation import ALL_NAV_VIEWS
from modules.comparison import compare_products
from modules.data_loader import get_product_by_id, get_reviews_for_product
from modules.sentiment import analyze_reviews_sentiment
from modules.aspect_analysis import analyze_reviews_aspects


APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

ALL_TEST_VIEWS = list(ALL_NAV_VIEWS) + [
    "🏠 Home / Discovery",
    "🔐 Sign In / Profile",
]

GUEST_PROFILE = {
    "authenticated": True,
    "is_guest": True,
    "auth_method": "guest",
    "display_name": "Guest Explorer",
    "avatar_letter": "G",
    "tier": "Guest Explorer",
    "tier_badge": "⚪ Guest",
    "saved_comparisons": [],
    "custom_presets": {},
}

SIGNED_IN_PROFILE = {
    "authenticated": True,
    "is_guest": False,
    "auth_method": "email_password",
    "identifier": "verified.member@reviewlens.test",
    "display_name": "Verified Member",
    "avatar_letter": "V",
    "tier": "Verified ReviewLens Member",
    "tier_badge": "🛡️ Verified",
    "member_since": "Nov 2026",
    "saved_comparisons": ["samsung-galaxy-s24-fe", "apple-iphone-15-pro-max"],
    "custom_presets": {},
}


class TestAllViewsSmoke(unittest.TestCase):
    """End-to-end AppTest rendering verification across all views and roles."""

    def setUp(self):
        os.environ["TESTING"] = "1"
        os.environ["REVIEWLENS_DEMO_MODE"] = "0"

    def _run_view(self, view_name: str, profile: dict, tray=None, selected_pid: str = "samsung-galaxy-s24-fe") -> AppTest:
        at = AppTest.from_file(APP_PATH, default_timeout=60)
        at.session_state["user_profile"] = dict(profile)
        at.session_state["nav_view"] = view_name
        at.session_state["sidebar_nav_radio"] = view_name
        at.session_state["selected_product_id"] = selected_pid
        at.session_state["compare_tray"] = list(tray) if tray is not None else [
            "samsung-galaxy-s24-fe",
            "apple-iphone-15-pro-max",
        ]
        at.session_state["intro_done"] = True
        at.run()
        return at

    def test_all_views_guest_session(self):
        """Every nav view renders cleanly under a guest session with no exceptions or st.error."""
        for view in ALL_TEST_VIEWS:
            with self.subTest(role="guest", view=view):
                at = self._run_view(view, GUEST_PROFILE)
                self.assertEqual(len(at.exception), 0, f"Guest view '{view}' raised exception: {at.exception}")
                self.assertEqual(len(at.error), 0, f"Guest view '{view}' showed st.error: {[e.value for e in at.error]}")

    def test_all_views_signed_in_session(self):
        """Every nav view renders cleanly under a signed-in session with no exceptions or st.error."""
        for view in ALL_TEST_VIEWS:
            with self.subTest(role="signed_in", view=view):
                at = self._run_view(view, SIGNED_IN_PROFILE)
                self.assertEqual(len(at.exception), 0, f"Signed-in view '{view}' raised exception: {at.exception}")
                self.assertEqual(len(at.error), 0, f"Signed-in view '{view}' showed st.error: {[e.value for e in at.error]}")

    def test_comparison_two_three_and_mixed_categories(self):
        """Product Comparison supports 2 & 3 same-category items and refuses mixed categories."""
        # 2 products same category (AppTest)
        at2 = self._run_view(
            "⚔️ Product Comparison",
            GUEST_PROFILE,
            tray=["samsung-galaxy-s24-fe", "apple-iphone-15-pro-max"],
        )
        self.assertEqual(len(at2.exception), 0)
        self.assertEqual(len(at2.error), 0)

        # 3 products same category (AppTest)
        at3 = self._run_view(
            "⚔️ Product Comparison",
            SIGNED_IN_PROFILE,
            tray=["samsung-galaxy-s24-fe", "apple-iphone-15-pro-max", "oneplus-12"],
        )
        at3.session_state["comp_p3"] = "oneplus-12"
        at3.run()
        self.assertEqual(len(at3.exception), 0)
        self.assertEqual(len(at3.error), 0)

        # Mixed category in compare tray displays warning and refuses cross-category engine comparison
        at_mix = self._run_view(
            "⚔️ Product Comparison",
            GUEST_PROFILE,
            tray=["samsung-galaxy-s24-fe", "apple-macbook-air-m3"],
        )
        self.assertEqual(len(at_mix.exception), 0)
        self.assertTrue(
            any("same category" in w.value.lower() for w in at_mix.warning),
            "Mixed-category comparison tray must display same-category warning."
        )

        # Engine-level mixed-category refusal
        phone = get_product_by_id("samsung-galaxy-s24-fe")
        laptop = get_product_by_id("apple-macbook-air-m3")
        p_sum = analyze_reviews_sentiment(get_reviews_for_product("samsung-galaxy-s24-fe"))
        l_sum = analyze_reviews_sentiment(get_reviews_for_product("apple-macbook-air-m3"))
        p_sum["aspects"] = analyze_reviews_aspects(get_reviews_for_product("samsung-galaxy-s24-fe"), "Smartphones")["aspects"]
        l_sum["aspects"] = analyze_reviews_aspects(get_reviews_for_product("apple-macbook-air-m3"), "Laptops")["aspects"]
        res = compare_products([
            {"product": phone, "summary": p_sum},
            {"product": laptop, "summary": l_sum},
        ])
        self.assertFalse(res["is_valid"])
        self.assertIn("same category", res["error"].lower())

    def test_logged_out_single_login_form_and_unique_keys(self):
        """Logged-out page renders exactly one Sign In form and has no duplicate widget keys."""
        at = AppTest.from_file(APP_PATH, default_timeout=60)
        at.run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(len(at.error), 0)
        # Exactly one Sign In button rendered in login mode
        sign_in_buttons = [b for b in at.button if b.label == "Sign In"]
        self.assertEqual(len(sign_in_buttons), 1, f"Expected 1 Sign In button, found {len(sign_in_buttons)}")

        # Verify static source of modules/auth.py has no duplicate explicit widget keys across active branches
        auth_src = Path(__file__).resolve().parent.parent / "modules" / "auth.py"
        keys = re.findall(r'(?<![a-zA-Z0-9_])key\s*=\s*"([^"]+)"', auth_src.read_text(encoding="utf-8"))
        self.assertEqual(len(keys), len(set(keys)), f"Duplicate widget keys in modules/auth.py: {[k for k in keys if keys.count(k) > 1]}")

    def test_failure_handling_missing_products_empty_reviews_zero_reviews(self):
        """Missing products.csv, empty reviews.csv, and 0-review products show friendly messages, never tracebacks."""
        import streamlit as st
        # 1. Missing products.csv
        st.cache_data.clear()
        try:
            with mock.patch("modules.data_loader.load_products_raw", return_value=pd.DataFrame()):
                at_no_prod = AppTest.from_file(APP_PATH, default_timeout=30)
                at_no_prod.session_state["user_profile"] = dict(GUEST_PROFILE)
                at_no_prod.session_state["intro_done"] = True
                at_no_prod.run()
                self.assertEqual(len(at_no_prod.exception), 0, f"Unexpected exception: {at_no_prod.exception}")
                self.assertTrue(
                    any("empty or missing" in e.value.lower() for e in at_no_prod.error),
                    "Missing products.csv should show friendly error message."
                )
        finally:
            st.cache_data.clear()

        # 2. Empty reviews.csv across analytics views
        try:
            with mock.patch("modules.data_loader.load_reviews_raw", return_value=pd.DataFrame()):
                for v in ["📦 Product Details", "🔍 Review Intelligence", "⚔️ Product Comparison", "🎯 Smart Recommendations"]:
                    with self.subTest(empty_reviews_view=v):
                        at_empty_rev = self._run_view(v, GUEST_PROFILE)
                        self.assertEqual(len(at_empty_rev.exception), 0)
                        self.assertEqual(len(at_empty_rev.error), 0)
        finally:
            st.cache_data.clear()

        # 3. Single product with 0 reviews
        empty_df = pd.DataFrame(columns=["review_id", "product_id", "review_text", "review_rating", "date", "verified_purchase"])
        sent = analyze_reviews_sentiment(empty_df)
        self.assertEqual(sent["total_reviews"], 0)
        asp = analyze_reviews_aspects(empty_df, category="Smartphones")
        self.assertTrue(all(not a["has_evidence"] for a in asp["aspects"]))

        with mock.patch("app.get_reviews_for_product", return_value=empty_df):
            for v in ["📦 Product Details", "🔍 Review Intelligence"]:
                with self.subTest(zero_review_product_view=v):
                    at_zero = self._run_view(v, GUEST_PROFILE)
                    self.assertEqual(len(at_zero.exception), 0)
                    self.assertEqual(len(at_zero.error), 0)

    def test_no_duplicate_headings_and_app_mode_smoke(self):
        """Comparison renders 'Product Comparison' header once (no body duplicate) and app=1 hides install controls."""
        for label, profile in [("guest", GUEST_PROFILE), ("signed_in", SIGNED_IN_PROFILE)]:
            with self.subTest(session=label):
                at_cmp = self._run_view("⚔️ Product Comparison", profile)
                self.assertEqual(len(at_cmp.exception), 0)
                md_text = "\n".join(str(m.value) for m in at_cmp.markdown)
                self.assertEqual(md_text.count("Product Comparison"), 2)  # once in topbar crumb, once in page header
                self.assertNotIn("## ⚔️ **Product Comparison**", md_text)

                at_app = AppTest.from_file(APP_PATH, default_timeout=25)
                at_app.session_state["user_profile"] = dict(profile)
                at_app.session_state["intro_done"] = True
                at_app.session_state["running_as_app"] = True
                at_app.session_state["nav_view"] = "🏠 Product Explorer & Storefront"
                at_app.run()
                self.assertEqual(len(at_app.exception), 0)
                self.assertFalse(any(b.key == "tb_btn_dl_auth" for b in at_app.button))
                self.assertFalse(any(b.key == "nav_btn_📲 Install App" for b in at_app.sidebar.button))


if __name__ == "__main__":
    unittest.main()
