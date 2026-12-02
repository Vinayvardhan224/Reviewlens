"""
Unit tests for Task 2 (scripts/health_check.py retries, backoff, OK/FAIL output).
"""

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

import requests

from scripts.health_check import run_health_check


class TestHealthCheck(unittest.TestCase):

    def test_immediate_ok_prints_ok_and_returns_zero(self):
        resp = MagicMock(status_code=200)
        buf = io.StringIO()
        with patch("scripts.health_check.requests.get", return_value=resp) as mock_get, \
             redirect_stdout(buf):
            code = run_health_check(url="https://example.streamlit.app", max_wait_seconds=10.0)
        self.assertEqual(code, 0)
        self.assertEqual(mock_get.call_count, 1)
        out = buf.getvalue()
        self.assertIn("OK:", out)
        self.assertIn("HTTP 200", out)

    def test_transient_error_retries_with_backoff_and_succeeds(self):
        ok_resp = MagicMock(status_code=200)
        side_effects = [
            requests.ConnectionError("waking up"),
            MagicMock(status_code=503),
            ok_resp,
        ]
        clock = [0.0, 0.1, 2.2, 2.3, 6.4, 6.5]
        buf = io.StringIO()
        with patch("scripts.health_check.requests.get", side_effect=side_effects), \
             patch("scripts.health_check.time.monotonic", side_effect=clock + [6.5] * 10), \
             patch("scripts.health_check.time.sleep") as mock_sleep, \
             redirect_stdout(buf):
            code = run_health_check(url="https://example.streamlit.app", max_wait_seconds=90.0, initial_backoff=2.0)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(mock_sleep.call_count, 2)
        self.assertIn("OK:", buf.getvalue())
        self.assertIn("attempts=3", buf.getvalue())

    def test_persistent_failure_times_out_and_prints_fail(self):
        # Monotonic advances past 90s on check after attempt 2
        clock = [0.0, 1.0, 1.0, 91.0, 91.0]
        buf = io.StringIO()
        with patch("scripts.health_check.requests.get", side_effect=requests.Timeout("timed out")), \
             patch("scripts.health_check.time.monotonic", side_effect=clock + [92.0] * 10), \
             patch("scripts.health_check.time.sleep"), \
             redirect_stdout(buf):
            code = run_health_check(url="https://example.streamlit.app", max_wait_seconds=90.0)
        self.assertEqual(code, 1)
        self.assertIn("FAIL:", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
