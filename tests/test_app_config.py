"""
Unit tests for ReviewLens Application Configuration (modules/app_config.py).
"""

import unittest
from unittest.mock import patch
from modules.app_config import (
    DEFAULT_APP_URL,
    get_app_url,
    DEFAULT_APK_URL,
    get_apk_url,
)


class TestAppConfig(unittest.TestCase):
    def test_default_app_url_value(self):
        """Verifies the canonical default app URL matches specification."""
        self.assertEqual(DEFAULT_APP_URL, "https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app")

    def test_get_app_url_fallback(self):
        """When secret APP_URL is unset or empty, get_app_url returns DEFAULT_APP_URL."""
        with patch("modules.app_config.get_secret", return_value=""):
            self.assertEqual(get_app_url(), DEFAULT_APP_URL)

        with patch("modules.app_config.get_secret", return_value=None):
            self.assertEqual(get_app_url(), DEFAULT_APP_URL)

    def test_get_app_url_configured(self):
        """When secret APP_URL is set to a valid https URL, get_app_url returns it."""
        custom_url = "https://my-custom-deploy.streamlit.app"
        with patch("modules.app_config.get_secret", return_value=custom_url):
            self.assertEqual(get_app_url(), custom_url)

    def test_get_app_url_rejects_non_https(self):
        """When secret APP_URL is non-https, get_app_url safely falls back to DEFAULT_APP_URL."""
        with patch("modules.app_config.get_secret", return_value="http://insecure.streamlit.app"):
            self.assertEqual(get_app_url(), DEFAULT_APP_URL)

    def test_default_apk_url_specification(self):
        """Verifies DEFAULT_APK_URL is https and points to the GitHub release."""
        self.assertEqual(
            DEFAULT_APK_URL,
            "https://github.com/Vinayvardhan224/Reviewlens/releases/latest/download/ReviewLens.apk",
        )
        self.assertTrue(DEFAULT_APK_URL.startswith("https://"))
        self.assertIn("github.com/Vinayvardhan224/Reviewlens/releases", DEFAULT_APK_URL)
        self.assertTrue(DEFAULT_APK_URL.endswith(".apk"))

    def test_get_apk_url_default_when_unset(self):
        """When secret APK_URL is unset or empty, get_apk_url returns DEFAULT_APK_URL."""
        with patch("modules.app_config.get_secret", return_value=""):
            url = get_apk_url()
            self.assertEqual(url, DEFAULT_APK_URL)
            self.assertTrue(url.startswith("https://"))
            self.assertIn("releases", url)

        with patch("modules.app_config.get_secret", return_value=None):
            self.assertEqual(get_apk_url(), DEFAULT_APK_URL)

    def test_get_apk_url_overridden_by_secret(self):
        """When secret APK_URL is set, it overrides the default URL."""
        custom_apk = "https://example.com/custom/release/ReviewLens-v2.apk"
        with patch("modules.app_config.get_secret", return_value=custom_apk):
            self.assertEqual(get_apk_url(), custom_apk)
            self.assertNotEqual(get_apk_url(), DEFAULT_APK_URL)


if __name__ == "__main__":
    unittest.main()
