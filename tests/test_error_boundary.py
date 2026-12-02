"""
Unit tests for Task 1 (Error Boundary safe_render & Streamlit control-flow passthrough).
"""

import logging
import os
import unittest
from unittest.mock import MagicMock, patch

import streamlit as st

from components.error_boundary import safe_render


class _FakeStopException(Exception):
    pass


# Rename class dynamically so _is_streamlit_control_exception recognizes StopException/RerunException
_FakeStopException.__name__ = "StopException"


class _FakeRerunException(Exception):
    pass


_FakeRerunException.__name__ = "RerunException"


class TestErrorBoundary(unittest.TestCase):

    def setUp(self):
        st.session_state.clear()
        os.environ.pop("REVIEWLENS_DEBUG", None)

    def tearDown(self):
        os.environ.pop("REVIEWLENS_DEBUG", None)

    def test_exception_shows_friendly_card_and_hides_traceback_by_default(self):
        """Raising inside safe_render shows friendly card, logs without exposing traceback when REVIEWLENS_DEBUG!=1."""
        rendered_md = []
        rendered_code = []

        def broken_view():
            raise RuntimeError("sensitive_db_url=postgres://secret")

        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)

        with patch("streamlit.markdown", side_effect=lambda txt, *a, **kw: rendered_md.append(str(txt))), \
             patch("streamlit.button", return_value=False), \
             patch("streamlit.columns", side_effect=lambda spec, *a, **kw: [mock_col] * (spec if isinstance(spec, int) else len(spec))), \
             patch("streamlit.code", side_effect=lambda txt, *a, **kw: rendered_code.append(str(txt))), \
             self.assertLogs("reviewlens.error_boundary", level=logging.ERROR) as log_ctx:
            safe_render("Test View", broken_view)

        joined_md = " ".join(rendered_md)
        self.assertIn("Something went wrong on this page", joined_md)
        self.assertNotIn("Traceback", joined_md)
        self.assertNotIn("secret", joined_md)
        self.assertEqual(rendered_code, [])
        self.assertTrue(any("Test View" in msg for msg in log_ctx.output))

    def test_debug_flag_reveals_traceback_in_code_block(self):
        """Setting REVIEWLENS_DEBUG=1 displays traceback in debug expander."""
        os.environ["REVIEWLENS_DEBUG"] = "1"
        rendered_code = []

        def broken_view():
            raise ValueError("boom debug detail")

        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)
        mock_exp = MagicMock()
        mock_exp.__enter__ = MagicMock(return_value=mock_exp)
        mock_exp.__exit__ = MagicMock(return_value=None)

        with patch("streamlit.markdown"), \
             patch("streamlit.button", return_value=False), \
             patch("streamlit.columns", side_effect=lambda spec, *a, **kw: [mock_col] * (spec if isinstance(spec, int) else len(spec))), \
             patch("streamlit.expander", return_value=mock_exp), \
             patch("streamlit.code", side_effect=lambda txt, *a, **kw: rendered_code.append(str(txt))), \
             self.assertLogs("reviewlens.error_boundary", level=logging.ERROR):
            safe_render("Debug View", broken_view)

        self.assertTrue(any("Traceback" in c and "boom debug detail" in c for c in rendered_code))

    def test_streamlit_stop_and_rerun_pass_through(self):
        """st.stop and st.rerun control-flow exceptions must pass through un-caught."""
        def stop_fn():
            raise _FakeStopException("halt")

        def rerun_fn():
            raise _FakeRerunException("rerun")

        with self.assertRaises(_FakeStopException):
            safe_render("Stop View", stop_fn)

        with self.assertRaises(_FakeRerunException):
            safe_render("Rerun View", rerun_fn)

    def test_try_again_and_go_home_buttons(self):
        """Try again triggers st.rerun and Go to Home triggers on_go_home navigation."""
        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)
        go_home = MagicMock()

        def broken_view():
            raise RuntimeError("oops")

        # Simulate clicking 'Try again'
        with patch("streamlit.markdown"), \
             patch("streamlit.columns", side_effect=lambda spec, *a, **kw: [mock_col] * len(spec)), \
             patch("streamlit.button", side_effect=lambda label, *a, **kw: label == "Try again"), \
             patch("streamlit.rerun") as mock_rerun, \
             self.assertLogs("reviewlens.error_boundary", level=logging.ERROR):
            safe_render("Home", broken_view, on_go_home=go_home)
            mock_rerun.assert_called_once()

        # Simulate clicking 'Go to Home'
        with patch("streamlit.markdown"), \
             patch("streamlit.columns", side_effect=lambda spec, *a, **kw: [mock_col] * len(spec)), \
             patch("streamlit.button", side_effect=lambda label, *a, **kw: label == "Go to Home"), \
             self.assertLogs("reviewlens.error_boundary", level=logging.ERROR):
            safe_render("Other View", broken_view, on_go_home=go_home)
            go_home.assert_called_once()


if __name__ == "__main__":
    unittest.main()
