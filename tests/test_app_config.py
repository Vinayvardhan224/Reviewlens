"""
Unit tests for ReviewLens Application Configuration (modules/app_config.py).
"""

import unittest
from unittest.mock import patch
from modules.app_config import DEFAULT_APP_URL, get_app_url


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


if __name__ == "__main__":
    unittest.main()
