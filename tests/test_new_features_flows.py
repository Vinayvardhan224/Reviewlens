"""
End-to-end AppTest integration tests for Task 2 (Saved Analyses UI),
Task 3 (Non-English warning & batch filtering), and Task 4 ('Try a sample' & 'Use sample file').
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

SIGNED_IN_MEMBER = {
    "authenticated": True,
    "is_guest": False,
    "auth_method": "email_password",
    "identifier": "tester@reviewlens.test",
    "display_name": "Tester",
    "avatar_letter": "T",
    "tier": "Verified Member",
    "tier_badge": "Verified",
    "saved_comparisons": [],
    "custom_presets": {},
}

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


class TestNewFeatureFlows(unittest.TestCase):

    def setUp(self):
        os.environ["TESTING"] = "1"
        os.environ["REVIEWLENS_DEMO_MODE"] = "0"

    def test_live_try_sample_and_non_english_warning(self):
        """Live Analyzer 'Try a sample' yields non-empty analysis and non-English input triggers warning."""
        at = AppTest.from_file(APP_PATH, default_timeout=60)
        at.session_state["user_profile"] = dict(GUEST_USER)
        at.session_state["nav_view"] = "🧪 Live Review Analyzer"
        at.session_state["sidebar_nav_radio"] = "🧪 Live Review Analyzer"
        at.session_state["intro_done"] = True
        at.run()
        self.assertFalse(at.exception)

        try_btn = next((b for b in at.button if b.key == "btn_live_try_sample"), None)
        self.assertIsNotNone(try_btn)
        try_btn.click().run()
        self.assertFalse(at.exception)
        self.assertIn("Diagnostic Results", " ".join(m.value for m in at.markdown))

        # Non-English review triggers explicit warning without exceptions
        at.session_state["live_sample_text"] = "यह फोन बहुत अच्छा है लेकिन कैमरा खराब है"
        at.run()
        self.assertFalse(at.exception)
        self.assertTrue(
            any("This looks non-English" in w.value for w in at.warning),
            "Expected non-English warning on Devanagari text",
        )

    def test_batch_use_sample_file_runs_analysis(self):
        """'Use sample file' button in Data Ingestion loads sample_reviews.xlsx cleanly with non-empty metrics."""
        at = AppTest.from_file(APP_PATH, default_timeout=60)
        at.session_state["user_profile"] = dict(GUEST_USER)
        at.session_state["nav_view"] = "📂 Data Ingestion & Validator"
        at.session_state["sidebar_nav_radio"] = "📂 Data Ingestion & Validator"
        at.session_state["intro_done"] = True
        at.run()
        self.assertFalse(at.exception)

        sample_btn = next((b for b in at.button if b.key == "btn_use_sample_file"), None)
        self.assertIsNotNone(sample_btn)
        sample_btn.click().run()
        self.assertFalse(at.exception)
        self.assertFalse(at.error)
        self.assertTrue(any("What we found" in i.value for i in at.info))
        self.assertGreaterEqual(len(at.metric), 4)

    def test_saved_analyses_flow_and_comparison_in_app(self):
        """Signed-in member can save from Review Intelligence, view on Saved Analyses, and compare two items."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_db = Path(tmp_dir) / "saved_analyses.json"
            with mock.patch("modules.saved_analyses.SAVED_ANALYSES_PATH", tmp_db):
                # 1. Visit Review Intelligence and save first product
                at = AppTest.from_file(APP_PATH, default_timeout=60)
                at.session_state["user_profile"] = dict(SIGNED_IN_MEMBER)
                at.session_state["nav_view"] = "🔍 Review Intelligence"
                at.session_state["sidebar_nav_radio"] = "🔍 Review Intelligence"
                at.session_state["selected_product_id"] = "samsung-galaxy-s24-fe"
                at.session_state["intro_done"] = True
                at.run()
                self.assertFalse(at.exception)

                save_btn = next((b for b in at.button if str(b.key or "").startswith("btn_save_analysis_prod_")), None)
                self.assertIsNotNone(save_btn)
                save_btn.click().run()
                self.assertFalse(at.exception)

                # 2. Switch product, save second item so side-by-side comparison activates
                at.session_state["selected_product_id"] = "apple-iphone-15-pro-max"
                at.run()
                save_btn2 = next((b for b in at.button if str(b.key or "").startswith("btn_save_analysis_prod_")), None)
                self.assertIsNotNone(save_btn2)
                save_btn2.click().run()

                # 3. Open Saved Analyses page -> renders stored counts + side-by-side compare
                at.sidebar.button(key="nav_btn_💾 Saved Analyses").click().run()
                self.assertFalse(at.exception)
                self.assertFalse(at.error)
                md_text = " ".join(m.value for m in at.markdown)
                self.assertIn("Compare with another saved item", md_text)


if __name__ == "__main__":
    unittest.main()
