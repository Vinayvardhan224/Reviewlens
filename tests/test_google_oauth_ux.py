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

    def test_normal_browser_tab_keeps_google_signin_enabled(self):
        at = AppTest.from_file(APP_PATH, default_timeout=45)
        at.session_state["intro_done"] = True
        fake_ctx = mock.MagicMock(is_embedded=False)
        with mock.patch("modules.auth.st.context", fake_ctx), \
             mock.patch("modules.auth._get_native_oidc_provider", return_value="google"), \
             mock.patch("modules.auth.st.login", mock.MagicMock(), create=True):
            at.run()

        self.assertEqual(len(at.exception), 0)
        labels = [b.label for b in at.button]
        self.assertIn("Continue with Google", labels)
        self.assertNotIn("Google (browser only)", labels)
        self.assertIn("btn_login_google_native", [b.key for b in at.button])

    def test_embedded_app_replaces_google_button_with_browser_link(self):
        # Case 1: ?app=1 query parameter (PWA / Android APK WebView wrapper)
        with self.subTest(context="app=1"):
            at = AppTest.from_file(APP_PATH, default_timeout=45)
            at.query_params["app"] = "1"
            at.session_state["intro_done"] = True
            at.run()

            self.assertEqual(len(at.exception), 0)
            self.assertEqual(len(at.warning), 0)
            self.assertEqual(len(at.error), 0)
            labels = [b.label for b in at.button]
            self.assertIn("Google (browser only)", labels)
            btn_keys = [b.key for b in at.button]
            self.assertNotIn("btn_login_google_native", btn_keys)
            self.assertIn("btn_submit_signin", btn_keys)
            self.assertIn("btn_auth_guest_preview", btn_keys)
            self.assertIn("btn_goto_signup", btn_keys)

            # Tap Google (browser only) -> calm note without red/yellow alert box
            at.button(key="btn_login_google_embedded").click().run()
            self.assertEqual(len(at.warning), 0)
            self.assertEqual(len(at.error), 0)
            md_text = " ".join(m.value for m in at.markdown)
            self.assertIn("Google doesn't allow sign-in inside installed apps.", md_text)
            self.assertNotIn("Open in Browser for Google Sign-In", md_text)

            # Sign-up screen remains accessible in app mode
            at.button(key="btn_goto_signup").click().run()
            self.assertIn("btn_submit_signup", [b.key for b in at.button])

            # Forgot password & OTP screen remains accessible in app mode
            at.button(key="btn_goto_login").click().run()
            at.button(key="btn_toggle_forgot").click().run()
            self.assertIn("btn_submit_forgot", [b.key for b in at.button])

        # Case 2: ?embed=true only (exposed by Streamlit via st.context.is_embedded)
        with self.subTest(context="embed=true"):
            at = AppTest.from_file(APP_PATH, default_timeout=45)
            at.session_state["intro_done"] = True
            fake_ctx = mock.MagicMock(is_embedded=True)
            with mock.patch("modules.auth.st.context", fake_ctx):
                at.run()
                self.assertEqual(len(at.exception), 0)
                labels = [b.label for b in at.button]
                self.assertIn("Google (browser only)", labels)
                at.button(key="btn_login_google_embedded").click().run()

            self.assertEqual(len(at.warning), 0)
            self.assertEqual(len(at.error), 0)
            md_text = " ".join(m.value for m in at.markdown)
            self.assertIn("Google doesn't allow sign-in inside installed apps.", md_text)
            self.assertIn("btn_submit_signin", [b.key for b in at.button])
            self.assertIn("btn_auth_guest_preview", [b.key for b in at.button])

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
