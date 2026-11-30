"""
Tests for ReviewLens opening visual intro animation component.
Verifies single-render session behavior, reduce effects suppression,
inline SVG logo components, CSS-only animations, responsive mobile tokens,
prefers-reduced-motion, and lack of <script> tags.
"""

import unittest
from unittest.mock import patch
import streamlit as st

from components.intro import (
    render_intro,
    get_intro_html,
    is_reduce_effects_active,
    _INTRO_CSS,
)


class TestIntroComponent(unittest.TestCase):
    """Test suite for opening visual intro animation overlay."""

    def setUp(self):
        # Reset session state before each test
        st.session_state.clear()

    def tearDown(self):
        st.session_state.clear()

    def test_render_intro_renders_once(self):
        """Verifies intro renders on first call and sets intro_done, but does not render on second call."""
        captured_markdown = []

        def mock_markdown(content, *args, **kwargs):
            captured_markdown.append(str(content))

        with patch("streamlit.markdown", side_effect=mock_markdown) as mock_md:
            render_intro()
            self.assertEqual(mock_md.call_count, 1)
            self.assertTrue(st.session_state.get("intro_done"))

            # Second call in same session must render nothing
            render_intro()
            self.assertEqual(mock_md.call_count, 1)

    def test_render_intro_skipped_when_reduce_effects_on(self):
        """Verifies intro is skipped if reduce-effects is active in session state."""
        # Test rl_reduce_effects
        st.session_state["rl_reduce_effects"] = True
        with patch("streamlit.markdown") as mock_md:
            render_intro()
            mock_md.assert_not_called()
            self.assertTrue(st.session_state.get("intro_done"))

        # Test chk_reduce_effects
        st.session_state.clear()
        st.session_state["chk_reduce_effects"] = True
        with patch("streamlit.markdown") as mock_md:
            render_intro()
            mock_md.assert_not_called()
            self.assertTrue(st.session_state.get("intro_done"))

    def test_is_reduce_effects_active(self):
        """Verifies is_reduce_effects_active checks session state properly."""
        self.assertFalse(is_reduce_effects_active())
        st.session_state["rl_reduce_effects"] = True
        self.assertTrue(is_reduce_effects_active())
        st.session_state.clear()
        st.session_state["chk_reduce_effects"] = True
        self.assertTrue(is_reduce_effects_active())

    def test_intro_contains_logo_svg_and_tagline(self):
        """Verifies intro HTML contains the ReviewLens inline SVG logo parts and exact tagline."""
        html = get_intro_html()

        # Tagline
        self.assertIn("Understand every review. Decide with evidence.", html)

        # Wordmark
        self.assertIn("Review", html)
        self.assertIn("Lens", html)
        self.assertIn("rl-intro-gradient", html)

        # SVG logo and components
        self.assertIn("<svg", html)
        self.assertIn("rl-intro-logo", html)
        self.assertIn("rl-intro-ring", html)
        self.assertIn("rl-intro-star", html)
        self.assertIn("rl-intro-handle", html)
        self.assertIn("#22D3EE", html)  # Cyan handle stroke

        # Accessibility attributes
        self.assertIn('aria-hidden="true"', html)
        self.assertIn('role="presentation"', html)

        # Skip control & progress line
        self.assertIn("Skip", html)
        self.assertIn("rl-intro-progress-bar", html)

    def test_intro_has_no_script_tags(self):
        """Verifies intro HTML and CSS contain zero executable JavaScript or <script> tags."""
        html = get_intro_html()
        self.assertNotIn("<script", html.lower())
        self.assertNotIn("javascript:", html.lower())
        self.assertNotIn("onload=", html.lower())
        self.assertNotIn("onerror=", html.lower())

    def test_intro_includes_prefers_reduced_motion(self):
        """Verifies CSS includes a prefers-reduced-motion media query that hides the overlay."""
        html = get_intro_html()
        self.assertIn("@media (prefers-reduced-motion: reduce)", html)
        self.assertIn("display: none !important", html)

    def test_intro_css_under_6kb(self):
        """Verifies intro CSS payload size is strictly under 6 KB (6144 bytes)."""
        css_len = len(_INTRO_CSS)
        self.assertLess(css_len, 6144, f"Intro CSS size is {css_len} bytes, must be under 6144 bytes")

    def test_intro_mobile_and_animation_tokens(self):
        """Verifies mobile responsiveness rules (96px logo, clamp, safe-area) and CSS animations."""
        html = get_intro_html()

        # Mobile 96px logo query
        self.assertIn("96px", html)
        self.assertIn("max-width: 640px", html)

        # Clamp scaling
        self.assertIn("clamp(", html)

        # Safe area insets
        self.assertIn("safe-area-inset", html)

        # Keyframe animations
        self.assertIn("stroke-dasharray", html)
        self.assertIn("stroke-dashoffset", html)
        self.assertIn("animation-fill-mode: forwards", html)
        self.assertIn("pointer-events: none", html)
        self.assertIn("visibility: hidden", html)


if __name__ == "__main__":
    unittest.main()
