"""
Unit tests for ReviewLens Robustness & System Integrity (Task 6).
Verifies:
  1. Smoke test: Dynamic import of every module and component with zero import errors.
  2. Nav view test: Renders every view in ALL_NAV_VIEWS under a guest session without unhandled exceptions.
  3. Friendly OTP error message when email or SMS gateways are unconfigured.
"""

import os
import glob
import importlib
from pathlib import Path
import unittest
from unittest import mock
import streamlit as st
from modules.navigation import ALL_NAV_VIEWS
from modules.otp_email import send_email_otp
from modules.auth import send_phone_otp


class TestSmokeAndViews(unittest.TestCase):

    def setUp(self):
        os.environ["TESTING"] = "1"
        os.environ["REVIEWLENS_DEMO_MODE"] = "0"
        st.session_state.clear()
        st.session_state["user_profile"] = {
            "authenticated": True,
            "is_guest": True,
            "auth_method": "guest",
            "display_name": "Guest Explorer",
            "tier": "Guest Explorer",
            "tier_badge": "⚪ Guest",
            "avatar_letter": "G",
            "member_since": "2026",
            "saved_comparisons": [],
            "custom_presets": {}
        }
        st.session_state["compare_tray"] = ["PROD-001"]
        st.session_state["selected_product_id"] = "PROD-001"
        st.session_state["cart"] = []

    def test_import_every_module(self):
        """Smoke test that dynamically imports every file in modules/ and components/."""
        project_root = Path(__file__).resolve().parent.parent
        targets = []
        for d in ("modules", "components"):
            for f in (project_root / d).glob("*.py"):
                if f.name != "__init__.py":
                    targets.append(f"{d}.{f.stem}")

        self.assertGreater(len(targets), 15)
        for mod_name in targets:
            with self.subTest(module=mod_name):
                try:
                    mod = importlib.import_module(mod_name)
                    self.assertIsNotNone(mod)
                except Exception as exc:
                    self.fail(f"Failed to import module {mod_name}: {exc}")

    def test_render_each_nav_view_guest_session(self):
        """Verifies that all 16 navigation views render without exceptions in a guest session."""
        import runpy

        app_path = str(Path(__file__).resolve().parent.parent / "app.py")

        for view in ALL_NAV_VIEWS:
            with self.subTest(view=view):
                st.session_state["nav_view"] = view
                try:
                    with mock.patch("streamlit.rerun"):
                        runpy.run_path(app_path, run_name="__main__")
                except Exception as e:
                    # Streamlit st.stop() raises StopException in some environments
                    if "StopException" not in type(e).__name__:
                        self.fail(f"View '{view}' raised unexpected exception: {type(e).__name__}: {e}")

    def test_friendly_otp_error_when_unconfigured(self):
        """Verifies friendly error message is returned when OTP email or SMS is not configured."""
        with mock.patch("modules.otp_email.is_smtp_configured", return_value=False), \
             mock.patch("modules.otp_email.is_demo_mode_enabled", return_value=False):
            email_res = send_email_otp("unconfigured@example.com")
            self.assertFalse(email_res["success"])
            self.assertIn("Email OTP isn't configured on this server; use Guest or password login.", email_res["message"])

        with mock.patch("modules.auth.is_sms_configured", return_value=False), \
             mock.patch("modules.auth.is_demo_mode_enabled", return_value=False):
            phone_res = send_phone_otp("+1", "5551234567")
            self.assertFalse(phone_res["success"])
            self.assertIn("SMS OTP isn't configured on this server; use Guest or password login.", phone_res["message"])


if __name__ == "__main__":
    unittest.main()
