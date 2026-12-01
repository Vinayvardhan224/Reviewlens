"""
Tests for ReviewLens opening visual intro animation component.
Verifies clock-based rerun-proof emission, reduce-effects skip behavior,
calm prefers-reduced-motion opacity fade, safe non-blocking fallback defaults,
inline SVG logo components, responsive mobile tokens, and zero <script> tags.
"""

import unittest
from unittest.mock import patch
import streamlit as st

from components.intro import (
    render_intro,
    get_intro_html,
    is_reduce_effects_active,
    INTRO_DURATION_SECONDS,
    _INTRO_CSS,
)


class TestIntroComponent(unittest.TestCase):
    """Test suite for rerun-proof opening visual intro animation overlay."""

    def setUp(self):
        st.session_state.clear()

    def tearDown(self):
        st.session_state.clear()

    def test_clock_based_reemit_and_completion(self):
        """With mocked clock: emitted on run 1, identical HTML re-emitted at +1s, not emitted at +4s."""
        captured_markdown = []

        def mock_markdown(content, *args, **kwargs):
            captured_markdown.append(str(content))

        with patch("components.intro._now", side_effect=[1000.0, 1001.0, 1004.0]), \
             patch("streamlit.markdown", side_effect=mock_markdown) as mock_md:
            # Run 1 (t = 1000.0): emits intro and records intro_started_at, intro_done stays False
            render_intro()
            self.assertEqual(mock_md.call_count, 1)
            self.assertEqual(st.session_state.get("intro_started_at"), 1000.0)
            self.assertFalse(bool(st.session_state.get("intro_done")))

            # Rerun at +1 s (t = 1001.0): re-emits IDENTICAL markup so animation keeps playing
            render_intro()
            self.assertEqual(mock_md.call_count, 2)
            self.assertEqual(captured_markdown[0], captured_markdown[1])
            self.assertFalse(bool(st.session_state.get("intro_done")))

            # Rerun at +4 s (t = 1004.0): past 3.2 s window -> stops emitting and sets intro_done=True
            render_intro()
            self.assertEqual(mock_md.call_count, 2)
            self.assertTrue(st.session_state.get("intro_done"))

            # Subsequent rerun never emits again even without relying on clock
            render_intro()
            self.assertEqual(mock_md.call_count, 2)

    def test_render_intro_skipped_when_reduce_effects_on(self):
        """Verifies intro is skipped entirely if reduce-effects toggle is active."""
        st.session_state["rl_reduce_effects"] = True
        with patch("streamlit.markdown") as mock_md:
            render_intro()
            mock_md.assert_not_called()
            self.assertTrue(st.session_state.get("intro_done"))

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

        self.assertIn("Understand every review. Decide with evidence.", html)
        self.assertIn("Review", html)
        self.assertIn("Lens", html)
        self.assertIn("rl-intro-gradient", html)

        self.assertIn("<svg", html)
        self.assertIn("rl-intro-logo", html)
        self.assertIn("rl-intro-ring", html)
        self.assertIn("rl-intro-star", html)
        self.assertIn("rl-intro-handle", html)
        self.assertIn("#22D3EE", html)

        self.assertIn('aria-hidden="true"', html)
        self.assertIn('role="presentation"', html)
        self.assertIn("Skip", html)
        self.assertIn("rl-intro-progress-bar", html)

    def test_intro_has_no_script_tags(self):
        """Verifies intro HTML and CSS contain zero executable JavaScript or <script> tags."""
        html = get_intro_html()
        self.assertNotIn("<script", html.lower())
        self.assertNotIn("javascript:", html.lower())
        self.assertNotIn("onload=", html.lower())
        self.assertNotIn("onerror=", html.lower())

    def test_intro_reduced_motion_calm_fade_still_renders_logo(self):
        """Verifies prefers-reduced-motion shows a calm ~1.4s opacity fade without hiding logo or blocking clicks."""
        html = get_intro_html()
        self.assertIn("@media (prefers-reduced-motion:reduce)", html)
        self.assertIn("@media (prefers-reduced-motion:no-preference)", html)
        self.assertIn("rlCalmFade 1.4s", html)
        reduce_block = html.split("@media (prefers-reduced-motion:reduce)")[1].split("@keyframes")[0]
        self.assertNotIn("display:none", reduce_block.replace(" ", ""))
        self.assertIn(".rl-intro-logo", reduce_block)
        self.assertIn("opacity:1", reduce_block.replace(" ", ""))

    def test_intro_css_under_6kb_and_safe_default_hidden(self):
        """Verifies intro CSS < 6 KB and overlay defaults to non-blocking hidden fallback outside motion queries."""
        css_len = len(_INTRO_CSS)
        self.assertLess(css_len, 6144, f"Intro CSS size is {css_len} bytes, must be under 6144 bytes")

        default_overlay_rule = _INTRO_CSS.split("#rl-intro-overlay {")[1].split("}")[0].replace(" ", "")
        self.assertIn("visibility:hidden", default_overlay_rule)
        self.assertIn("pointer-events:none", default_overlay_rule)
        self.assertIn("opacity:0", default_overlay_rule)

    def test_intro_mobile_and_animation_tokens(self):
        """Verifies mobile responsiveness rules (96px logo, clamp, safe-area) and final click-through keyframes."""
        html = get_intro_html()
        html_nospace = html.replace(" ", "")
        self.assertIn("96px", html)
        self.assertIn("max-width:640px", html_nospace)
        self.assertIn("clamp(", html)
        self.assertIn("safe-area-inset", html)
        self.assertIn("stroke-dasharray", html)
        self.assertIn("stroke-dashoffset", html)
        self.assertIn("animation-fill-mode:forwards", html_nospace)
        self.assertIn("pointer-events:none", html_nospace)
        self.assertIn("visibility:hidden", html_nospace)
        self.assertAlmostEqual(INTRO_DURATION_SECONDS, 3.2)


if __name__ == "__main__":
    unittest.main()
