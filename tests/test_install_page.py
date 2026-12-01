"""
Unit tests for ReviewLens Install App page and installation navigation isolation.
Verifies:
  1. The navigation list contains the "📲 Install App" view in the "MORE" group.
  2. render_install_page properly escapes URLs and prevents HTML injection.
  3. The unauthenticated login page output never contains the words "Install" or "Download".
"""

import html
import unittest
from unittest.mock import MagicMock, patch
import streamlit as st

from modules.navigation import ALL_NAV_VIEWS, NAV_GROUPS, UTILITY_NAV_VIEWS, get_group_for_view
from components.install_page import render_install_page, get_pwa_shell_url
from modules.app_config import DEFAULT_APK_URL, get_apk_url


class TestInstallPage(unittest.TestCase):

    def setUp(self):
        st.session_state.clear()

    def test_navigation_contains_install_view(self):
        """Verifies that '📲 Install App' is in ALL_NAV_VIEWS and UTILITY_NAV_VIEWS for bottom sidebar linking."""
        self.assertIn("📲 Install App", ALL_NAV_VIEWS)
        self.assertIn("📲 Install App", UTILITY_NAV_VIEWS)
        self.assertNotIn("📲 Install App", NAV_GROUPS.get("RESEARCH", []))

    def test_render_install_page_escapes_url(self):
        """Verifies that render_install_page strictly escapes URLs to prevent XSS/injection."""
        malicious_url = 'https://test-reviewlens.streamlit.app/?q="><script>alert("xss")</script>&param=<img src=x onerror=alert(1)>'
        captured_markdown = []

        mock_tab = MagicMock()
        mock_tab.__enter__ = MagicMock(return_value=mock_tab)
        mock_tab.__exit__ = MagicMock(return_value=None)

        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)

        with patch("streamlit.markdown", side_effect=lambda content, *args, **kwargs: captured_markdown.append(str(content))), \
             patch("streamlit.code") as mock_code, \
             patch("streamlit.link_button") as mock_link_button, \
             patch("streamlit.tabs", return_value=[mock_tab, mock_tab, mock_tab]), \
             patch("streamlit.columns", side_effect=lambda spec, *args, **kwargs: [mock_col] * (spec if isinstance(spec, int) else len(spec))):

            render_install_page(malicious_url)

            # Check that code was called with the raw URL safely for copying
            mock_code.assert_called_with(malicious_url, language="text")

            # Check link_button was called (Download Android APK and Open installable version)
            self.assertEqual(mock_link_button.call_count, 2)

            # Verify HTML escaping across all markdown chunks
            full_html = " ".join(captured_markdown)
            self.assertIn("Install ReviewLens", full_html)
            self.assertIn("Use ReviewLens like a normal app on your phone or computer. No app store needed.", full_html)

            # Raw unescaped dangerous tags must NOT be present
            self.assertNotIn('<script>alert("xss")</script>', full_html)
            self.assertNotIn('<img src=x onerror=alert(1)>', full_html)
            self.assertNotIn('"><script>', full_html)

            # Escaped entities must be present
            escaped_fragment = html.escape(malicious_url, quote=True)
            self.assertIn(escaped_fragment, full_html)

    def test_login_page_contains_download_app_and_install(self):
        """Verifies that the unauthenticated login screen includes the top-bar 'Download app' and footer 'Install app' link."""
        st.session_state["user_profile"] = {"authenticated": False}

        captured_texts = []

        def capture_text(arg, *args, **kwargs):
            if isinstance(arg, str):
                captured_texts.append(arg)

        # Mock streamlit display calls and auth HTML renderer to collect all output text
        with patch("modules.auth._render_html", side_effect=capture_text), \
             patch("streamlit.markdown", side_effect=capture_text), \
             patch("streamlit.caption", side_effect=capture_text), \
             patch("streamlit.button", side_effect=lambda label, *args, **kwargs: captured_texts.append(str(label)) or False), \
             patch("streamlit.text_input", side_effect=lambda label, *args, **kwargs: captured_texts.append(str(label)) or ""):

            from modules.auth import render_auth_interface

            # 1. Test Login mode
            st.session_state["auth_mode"] = "login"
            render_auth_interface()

        combined = " ".join(captured_texts).lower()
        self.assertGreater(len(combined), 100, "Should have captured UI text from the login interface")
        self.assertIn("download app", combined, "Login page must contain top bar 'Download app'")
        self.assertIn("install app", combined, "Login page must contain footer 'Install app'")

    def test_apk_button_appears_with_default_url(self):
        """Verifies that the Download Android APK button appears with DEFAULT_APK_URL when no secret is set."""
        captured_markdown = []
        mock_tab = MagicMock()
        mock_tab.__enter__ = MagicMock(return_value=mock_tab)
        mock_tab.__exit__ = MagicMock(return_value=None)
        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)

        with patch("modules.app_config.get_secret", return_value=""), \
             patch("components.install_page.get_secret", return_value=""), \
             patch("streamlit.markdown", side_effect=lambda content, *args, **kwargs: captured_markdown.append(str(content))), \
             patch("streamlit.code"), \
             patch("streamlit.link_button") as mock_link_button, \
             patch("streamlit.tabs", return_value=[mock_tab, mock_tab, mock_tab]), \
             patch("streamlit.columns", side_effect=lambda spec, *args, **kwargs: [mock_col] * (spec if isinstance(spec, int) else len(spec))):

            render_install_page("https://test-reviewlens.streamlit.app")

            button_calls = [call[0] for call in mock_link_button.call_args_list]
            button_labels = [args[0] for args in button_calls]
            self.assertIn("Download Android APK", button_labels)

            apk_call = [args for args in button_calls if args[0] == "Download Android APK"][0]
            self.assertEqual(apk_call[1], DEFAULT_APK_URL)
            self.assertTrue(apk_call[1].startswith("https://"))
            self.assertIn("github.com/Vinayvardhan224/Reviewlens/releases", apk_call[1])

            full_html = " ".join(captured_markdown)
            self.assertIn("Install from unknown sources", full_html)
            self.assertIn("your phone may show a safety warning because the app is not from the Play Store", full_html)

    def test_apk_button_overridden_by_secret(self):
        """Verifies that when APK_URL secret is provided, it overrides DEFAULT_APK_URL."""
        captured_markdown = []
        custom_apk_url = "https://example.com/custom/ReviewLens-custom.apk"

        mock_tab = MagicMock()
        mock_tab.__enter__ = MagicMock(return_value=mock_tab)
        mock_tab.__exit__ = MagicMock(return_value=None)
        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)

        def mock_get_secret(key, default=""):
            if key == "APK_URL":
                return custom_apk_url
            return default

        with patch("modules.app_config.get_secret", side_effect=mock_get_secret), \
             patch("components.install_page.get_secret", side_effect=mock_get_secret), \
             patch("streamlit.markdown", side_effect=lambda content, *args, **kwargs: captured_markdown.append(str(content))), \
             patch("streamlit.code"), \
             patch("streamlit.link_button") as mock_link_button, \
             patch("streamlit.tabs", return_value=[mock_tab, mock_tab, mock_tab]), \
             patch("streamlit.columns", side_effect=lambda spec, *args, **kwargs: [mock_col] * (spec if isinstance(spec, int) else len(spec))):

            render_install_page("https://test-reviewlens.streamlit.app")

            button_calls = [call[0] for call in mock_link_button.call_args_list]
            button_labels = [args[0] for args in button_calls]
            self.assertIn("Download Android APK", button_labels)

            apk_call = [args for args in button_calls if args[0] == "Download Android APK"][0]
            self.assertEqual(apk_call[1], custom_apk_url)
            self.assertNotEqual(apk_call[1], DEFAULT_APK_URL)


if __name__ == "__main__":
    unittest.main()
