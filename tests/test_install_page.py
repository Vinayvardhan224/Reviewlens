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

from modules.navigation import ALL_NAV_VIEWS, NAV_GROUPS, get_group_for_view
from components.install_page import render_install_page, get_pwa_shell_url


class TestInstallPage(unittest.TestCase):

    def setUp(self):
        st.session_state.clear()

    def test_navigation_contains_install_view(self):
        """Verifies that '📲 Install App' is defined in NAV_GROUPS['MORE'] and ALL_NAV_VIEWS."""
        self.assertIn("📲 Install App", ALL_NAV_VIEWS)
        self.assertIn("📲 Install App", NAV_GROUPS["MORE"])
        self.assertEqual(get_group_for_view("📲 Install App"), "MORE")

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

            # Check link_button was called
            mock_link_button.assert_called_once()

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

    def test_apk_button_hidden_when_apk_url_unset(self):
        """Verifies that the Download APK button and instructions are hidden when APK_URL is not set."""
        captured_markdown = []
        mock_tab = MagicMock()
        mock_tab.__enter__ = MagicMock(return_value=mock_tab)
        mock_tab.__exit__ = MagicMock(return_value=None)
        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)

        with patch("components.install_page.get_secret", return_value=""), \
             patch("streamlit.markdown", side_effect=lambda content, *args, **kwargs: captured_markdown.append(str(content))), \
             patch("streamlit.code"), \
             patch("streamlit.link_button") as mock_link_button, \
             patch("streamlit.tabs", return_value=[mock_tab, mock_tab, mock_tab]), \
             patch("streamlit.columns", side_effect=lambda spec, *args, **kwargs: [mock_col] * (spec if isinstance(spec, int) else len(spec))):

            render_install_page("https://test-reviewlens.streamlit.app")

            # Check that "Download APK" link_button was NOT called
            for call in mock_link_button.call_args_list:
                args, _ = call
                self.assertNotEqual(args[0], "Download APK")

            full_html = " ".join(captured_markdown)
            self.assertNotIn("Install from unknown sources", full_html)

    def test_apk_button_visible_when_apk_url_set(self):
        """Verifies that the Download APK button and instructions appear when APK_URL secret is provided."""
        captured_markdown = []
        test_apk_url = "https://github.com/Vinayvardhan224/Reviewlens/releases/download/v1.0.0/ReviewLens.apk"

        mock_tab = MagicMock()
        mock_tab.__enter__ = MagicMock(return_value=mock_tab)
        mock_tab.__exit__ = MagicMock(return_value=None)
        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)

        def mock_get_secret(key, default=""):
            if key == "APK_URL":
                return test_apk_url
            return default

        with patch("components.install_page.get_secret", side_effect=mock_get_secret), \
             patch("streamlit.markdown", side_effect=lambda content, *args, **kwargs: captured_markdown.append(str(content))), \
             patch("streamlit.code"), \
             patch("streamlit.link_button") as mock_link_button, \
             patch("streamlit.tabs", return_value=[mock_tab, mock_tab, mock_tab]), \
             patch("streamlit.columns", side_effect=lambda spec, *args, **kwargs: [mock_col] * (spec if isinstance(spec, int) else len(spec))):

            render_install_page("https://test-reviewlens.streamlit.app")

            # Check link_button was called with "Download APK" and test_apk_url
            button_calls = [call[0] for call in mock_link_button.call_args_list]
            button_labels = [args[0] for args in button_calls]
            self.assertIn("Download APK", button_labels)

            # Find the specific call for "Download APK"
            apk_call = [args for args in button_calls if args[0] == "Download APK"][0]
            self.assertEqual(apk_call[1], test_apk_url)

            # Check required instruction text is present
            full_html = " ".join(captured_markdown)
            self.assertIn("Open the file and allow 'Install from unknown sources'. iPhone: use Add to Home Screen.", full_html)


if __name__ == "__main__":
    unittest.main()
