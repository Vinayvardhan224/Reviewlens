"""Tests for Google Sign-In UX inside installed app (app=1/embed=true), fallback & unverified email."""

import os
from pathlib import Path
import unittest
from unittest import mock

from streamlit.testing.v1 import AppTest

from modules import auth

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


class TestGoogleOAuthUX(unittest.TestCase):
    """Verify Google Sign-In edge cases without real credentials or network calls."""

    def setUp(self):
        os.environ["TESTING"] = "1"
        os.environ["REVIEWLENS_DEMO_MODE"] = "0"

    def test_embedded_app_replaces_google_button_with_browser_link(self):
        # Case 1: ?app=1 query parameter (PWA / Android APK WebView wrapper)
        with self.subTest(context="app=1"):
            at = AppTest.from_file(APP_PATH, default_timeout=45)
            at.query_params["app"] = "1"
            at.session_state["intro_done"] = True
            at.run()

            self.assertEqual(len(at.exception), 0)
            captions = " ".join(c.value for c in at.caption)
            self.assertIn("Google sign-in opens in your browser", captions)
            btn_keys = [b.key for b in at.button]
            self.assertNotIn("btn_login_google_native", btn_keys)
            self.assertNotIn("btn_login_google", btn_keys)
            self.assertIn("btn_submit_signin", btn_keys)
            self.assertIn("btn_auth_guest_preview", btn_keys)

        # Case 2: ?embed=true (exposed by Streamlit via st.context.is_embedded)
        with self.subTest(context="embed=true"):
            at = AppTest.from_file(APP_PATH, default_timeout=45)
            at.session_state["intro_done"] = True
            fake_ctx = mock.MagicMock(is_embedded=True)
            with mock.patch("modules.auth.st.context", fake_ctx):
                at.run()

            self.assertEqual(len(at.exception), 0)
            captions = " ".join(c.value for c in at.caption)
            self.assertIn("Google sign-in opens in your browser", captions)
            btn_keys = [b.key for b in at.button]
            self.assertNotIn("btn_login_google_native", btn_keys)
            self.assertNotIn("btn_login_google", btn_keys)
            self.assertIn("btn_submit_signin", btn_keys)
            self.assertIn("btn_auth_guest_preview", btn_keys)

    def test_unconfigured_or_missing_st_login_shows_friendly_unavailable_message(self):
        secret_leak = "GOCSPX-DO_NOT_LEAK_THIS_SECRET"
        at = AppTest.from_file(APP_PATH, default_timeout=45)
        at.session_state["intro_done"] = True
        at.session_state["auth_mode"] = "google"
        with mock.patch("modules.auth.is_google_oauth_configured", return_value=False):
            at.run()

        self.assertEqual(len(at.exception), 0)
        warnings = " ".join(w.value for w in at.warning)
        self.assertIn("Google sign-in is not available on this server", warnings)
        self.assertNotIn("Traceback", warnings)
        self.assertNotIn(secret_leak, warnings)

        # Also test when st.login raises inside _trigger_native_google_login
        with mock.patch("modules.auth._is_embedded_google_blocked", return_value=False), \
             mock.patch("modules.auth._get_native_oidc_provider", return_value="google"), \
             mock.patch("modules.auth.st.login", side_effect=RuntimeError(f"boom {secret_leak}"), create=True), \
             mock.patch("modules.auth.st.error") as err_mock:
            ok = auth._trigger_native_google_login()
            self.assertFalse(ok)
            err_mock.assert_called_once_with("Google sign-in is not available on this server")
            self.assertNotIn(secret_leak, err_mock.call_args[0][0])

    def test_unverified_google_email_stays_on_login_page_with_clear_message(self):
        fake_user = mock.MagicMock(
            is_logged_in=True,
            email="unverified@gmail.com",
            name="Unverified User",
            email_verified=False,
        )
        at = AppTest.from_file(APP_PATH, default_timeout=45)
        at.session_state["intro_done"] = True
        with mock.patch("modules.auth.st.user", fake_user, create=True):
            at.run()

        self.assertEqual(len(at.exception), 0)
        self.assertFalse(at.session_state["user_profile"]["authenticated"])
        errors = " ".join(e.value for e in at.error)
        self.assertIn("not verified", errors.lower())
        # Still on login page (Sign In button rendered)
        self.assertIn("btn_submit_signin", [b.key for b in at.button])


if __name__ == "__main__":
    unittest.main()
