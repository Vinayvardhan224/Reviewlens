"""
Unit tests for Mobile Polish (<= 480px), ?app=1 / ?embed=true detection,
welcome banner single-row layout, scrollable category chips, and duplicate heading removal.
"""

import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from components.comparison_view import render_comparison_view, _render_html as cmp_render_html
from components.install_page import render_install_content
from components.theme import get_theme_css
from components.top_bar import get_top_bar_html
from modules.app_config import is_running_as_app, is_apk_release_available, DEFAULT_APK_URL

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestMobilePolish(unittest.TestCase):
    def setUp(self):
        st.session_state.clear()
        try:
            st.query_params.clear()
        except Exception:
            pass

    def tearDown(self):
        st.session_state.clear()
        try:
            st.query_params.clear()
        except Exception:
            pass

    def test_mobile_480px_css_topbar_banner_chips_spacing(self):
        """Verifies <=480px CSS rules for top bar, banner buttons row, category chips, and 16px/12px spacing."""
        css = get_theme_css(reduce_effects=False)
        self.assertIn("@media (max-width: 480px)", css)
        block = css[css.index("@media (max-width: 480px)"):]

        # Top bar: page name flex:1 min-width:0, 40px circle avatar, Install app hidden on <=480px, gap 8px
        self.assertIn(".rl-tb-dl-auth", block)
        self.assertIn(".rl-tb-crumb", block)
        self.assertIn("min-height: 28px !important", block)
        self.assertIn(":has(.rl-tb-avatar-btn) div[data-testid=\"stButton\"] button", block)
        self.assertIn("flex: 1 1 auto !important", block)
        self.assertIn("min-width: 0 !important", block)
        self.assertIn("width: 40px !important", block)
        self.assertIn("height: 40px !important", block)
        self.assertIn("border-radius: 9999px !important", block)
        self.assertIn("gap: 8px !important", block)

        # Page spacing: 16px side padding, 12px vertical gaps
        self.assertIn("padding: 8px 16px 24px 16px !important", block)
        self.assertIn("gap: 12px !important", block)

        # Welcome banner one-row action buttons
        self.assertIn('[data-testid="stMain"] div[data-testid="stHorizontalBlock"]:has(.rl-home-banner)', block)
        self.assertNotIn('div[data-testid="stMain"] div[data-testid="stHorizontalBlock"]:has(.rl-home-banner)', block)
        self.assertIn(":has(.rl-home-banner)", block)
        self.assertIn(":nth-child(2)", block)
        self.assertIn(":nth-child(3)", block)
        self.assertIn("width: 44px !important", block)

        # Horizontal scrollable category chips
        self.assertIn('div[role="radiogroup"]', block)
        self.assertIn('div[role="radiogroup"] > div', block)
        self.assertIn("overflow-x: auto !important", block)
        self.assertIn("flex-wrap: nowrap !important", block)
        self.assertIn("scrollbar-width: none !important", block)

        # No harsh 110px truncation on <=390px breadcrumb
        idx_390 = css.index("@media (max-width: 390px)")
        self.assertNotIn("max-width: 110px", css[idx_390:idx_390 + 500])

        # Signed-in top bar HTML contains page name and avatar
        tb_html = get_top_bar_html(
            is_authenticated=True,
            user={"authenticated": True, "display_name": "Alex", "avatar_letter": "A"},
            compare_count=2,
            active_nav="⚔️ Product Comparison",
        )
        self.assertIn("Product Comparison", tb_html)
        self.assertIn("rl-sb-avatar", tb_html)
        self.assertIn(">A<", tb_html)

    def test_running_as_app_flag_and_control_hiding(self):
        """With app=1, running_as_app persists and hides Install app, Download APK, and Open installable version."""
        # Without app=1: shown
        self.assertFalse(is_running_as_app())
        self.assertIn("Install app", get_top_bar_html(is_authenticated=True, user={"authenticated": True}))
        self.assertIn("Download app", get_top_bar_html(is_authenticated=False))

        mock_tab = MagicMock()
        mock_tab.__enter__ = MagicMock(return_value=mock_tab)
        mock_tab.__exit__ = MagicMock(return_value=None)
        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)

        with patch("streamlit.markdown"), \
             patch("streamlit.code"), \
             patch("streamlit.tabs", return_value=[mock_tab, mock_tab, mock_tab]), \
             patch("streamlit.columns", side_effect=lambda s, *a, **kw: [mock_col] * (s if isinstance(s, int) else len(s))), \
             patch("streamlit.link_button") as mock_links_open:
            render_install_content("https://example.streamlit.app")
            labels_open = [c.args[0] for c in mock_links_open.call_args_list]
            self.assertIn("Download Android APK", labels_open)
            self.assertIn("Open installable version", labels_open)

        # With app=1: persisted in session_state and hidden across reruns
        with patch.object(st, "query_params", {"app": "1"}):
            self.assertTrue(is_running_as_app())
        self.assertTrue(st.session_state.get("running_as_app"))
        # Survives rerun even after query_params clears
        self.assertTrue(is_running_as_app())

        self.assertNotIn("Install app", get_top_bar_html(is_authenticated=True, user={"authenticated": True}))
        self.assertNotIn("Download app", get_top_bar_html(is_authenticated=False))

        with patch("streamlit.markdown"), \
             patch("streamlit.code"), \
             patch("streamlit.tabs", return_value=[mock_tab, mock_tab, mock_tab]), \
             patch("streamlit.columns", side_effect=lambda s, *a, **kw: [mock_col] * (s if isinstance(s, int) else len(s))), \
             patch("streamlit.link_button") as mock_links_app:
            render_install_content("https://example.streamlit.app")
            labels_app = [c.args[0] for c in mock_links_app.call_args_list]
            self.assertNotIn("Download Android APK", labels_app)
            self.assertNotIn("Open installable version", labels_app)

    def test_apptest_hides_install_controls_when_running_as_app(self):
        """End-to-end AppTest verifies Install app button disappears when running_as_app=True."""
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["intro_done"] = True
        at.session_state["running_as_app"] = True
        at.session_state["user_profile"] = {
            "authenticated": True,
            "is_guest": True,
            "auth_method": "guest",
            "display_name": "Guest Explorer",
            "avatar_letter": "G",
        }
        at.session_state["nav_view"] = "🏠 Product Explorer & Storefront"
        at.session_state["sidebar_nav_radio"] = "🏠 Product Explorer & Storefront"
        at.run()
        self.assertFalse(at.exception)
        self.assertFalse(any(b.key == "tb_btn_dl_auth" for b in at.button))
        self.assertFalse(any(b.key == "nav_btn_📲 Install App" for b in at.sidebar.button))

    def test_no_duplicate_heading_on_comparison_view(self):
        """Product Comparison view must not emit a duplicate 'Product Comparison' heading or caption."""
        df = pd.DataFrame([
            {"product_id": "p1", "product_name": "Phone A", "category": "Smartphones", "brand": "A", "price": 50000, "rating": 4.5, "review_count": 100},
            {"product_id": "p2", "product_name": "Phone B", "category": "Smartphones", "brand": "B", "price": 55000, "rating": 4.2, "review_count": 90},
        ])
        captured = []
        with patch("streamlit.markdown", side_effect=lambda txt, *a, **kw: captured.append(str(txt))), \
             patch("streamlit.caption", side_effect=lambda txt, *a, **kw: captured.append(str(txt))), \
             patch("streamlit.selectbox", side_effect=["Smartphones", "p1", "p2", "— None —"]), \
             patch("streamlit.columns", side_effect=lambda s, *a, **kw: [MagicMock(__enter__=lambda self: self, __exit__=lambda *x: None) for _ in range(s if isinstance(s, int) else len(s))]), \
             patch("streamlit.button", return_value=False), \
             patch("streamlit.warning"), \
             patch("streamlit.info"), \
             patch("streamlit.expander", return_value=MagicMock(__enter__=lambda s: s, __exit__=lambda *x: None)), \
             patch("streamlit.plotly_chart"), \
             patch("streamlit.dataframe"), \
             patch("components.comparison_view.get_reviews_for_product", return_value=pd.DataFrame()), \
             patch("components.comparison_view.compare_products", return_value={"error": "insufficient"}):
            render_comparison_view(df, ["p1", "p2"])

        joined = "\n".join(captured)
        self.assertNotIn("## ⚔️ **Product Comparison**", joined)
        self.assertNotIn("Shopper-friendly, evidence-based head-to-head evaluation", joined)

    def test_pwa_and_android_append_embed_and_app_params(self):
        """PWA shell, config.js, and Android wrapper configs append ?embed=true&app=1."""
        cfg_js = (PROJECT_ROOT / "pwa" / "config.js").read_text(encoding="utf-8")
        pwa_html = (PROJECT_ROOT / "pwa" / "index.html").read_text(encoding="utf-8")
        cap_json = json.loads((PROJECT_ROOT / "android" / "capacitor.config.json").read_text(encoding="utf-8"))
        and_html = (PROJECT_ROOT / "android" / "www" / "index.html").read_text(encoding="utf-8")
        deploy_md = (PROJECT_ROOT / "DEPLOY.md").read_text(encoding="utf-8")
        pwa_readme = (PROJECT_ROOT / "pwa" / "README.md").read_text(encoding="utf-8")

        self.assertIn("embed=true&app=1", cfg_js)
        self.assertIn("buildAppUrl", cfg_js)
        self.assertIn("embed=true", pwa_html)
        self.assertIn("app=1", pwa_html)
        self.assertIn("embed=true", cap_json["server"]["url"])
        self.assertIn("app=1", cap_json["server"]["url"])
        self.assertIn("embed=true&app=1", and_html)
        self.assertIn("Built with Streamlit", deploy_md)
        self.assertIn("?embed=true&app=1", deploy_md)
        self.assertIn("Built with Streamlit", pwa_readme)
        self.assertIn("?embed=true&app=1", pwa_readme)

    def test_apk_release_availability_and_pwa_404_guard(self):
        """Missing GitHub release disables broken APK link; custom URL enables it."""
        mock_tab = MagicMock()
        mock_tab.__enter__ = MagicMock(return_value=mock_tab)
        mock_tab.__exit__ = MagicMock(return_value=None)
        mock_col = MagicMock()
        mock_col.__enter__ = MagicMock(return_value=mock_col)
        mock_col.__exit__ = MagicMock(return_value=None)

        with patch("modules.app_config._probe_apk_cached", return_value=False), \
             patch("modules.app_config.get_secret", return_value=""):
            self.assertFalse(is_apk_release_available(DEFAULT_APK_URL))

        with patch("modules.app_config.get_secret", return_value=""), \
             patch("components.install_page.get_secret", return_value=""), \
             patch("components.install_page.is_apk_release_available", return_value=False), \
             patch("streamlit.markdown"), \
             patch("streamlit.caption") as mock_cap, \
             patch("streamlit.code"), \
             patch("streamlit.tabs", return_value=[mock_tab, mock_tab, mock_tab]), \
             patch("streamlit.columns", side_effect=lambda s, *a, **kw: [mock_col] * (s if isinstance(s, int) else len(s))), \
             patch("streamlit.link_button") as mock_links:
            render_install_content("https://example.streamlit.app")
            apk_call = next(c for c in mock_links.call_args_list if c.args[0] == "Download Android APK")
            self.assertTrue(apk_call.kwargs.get("disabled"))
            self.assertTrue(any("not published on GitHub Releases yet" in str(c) for c in mock_cap.call_args_list))

        pwa_html = (PROJECT_ROOT / "pwa" / "index.html").read_text(encoding="utf-8")
        self.assertIn("api.github.com/repos/Vinayvardhan224/Reviewlens/releases/latest", pwa_html)

    def test_comparison_html_block_strips_indents_and_catch_prefix(self):
        """Comparison view HTML helper avoids Markdown code blocks and duplicate 'The catch:' prefix."""
        captured = []
        with patch("streamlit.markdown", side_effect=lambda t, *a, **kw: captured.append(str(t))):
            cmp_render_html("""
                <div>
                    <table>
                        <tbody><tr><td>Spec</td></tr></tbody>
                    </table>
                </div>
            """)
        self.assertTrue(captured)
        for line in captured[0].splitlines():
            self.assertFalse(line.startswith("    "), f"Indented HTML line triggers Markdown code block: {line!r}")

        comp_src = (PROJECT_ROOT / "components" / "comparison_view.py").read_text(encoding="utf-8")
        self.assertIn("r\"^\\s*the\\s+catch\\s*:\\s*\"", comp_src)

    def test_desktop_topbar_right_alignment_profile_and_install_toggle(self):
        """Desktop top bar aligns controls right, avatar toggles Profile open/closed, and Install app navigates cleanly."""
        css = get_theme_css(reduce_effects=False)
        self.assertIn("flex: 0 1 260px !important", css)
        self.assertIn("flex: 0 0 36px !important", css)
        self.assertIn('div[data-testid="stDialog"] [role="dialog"]', css)

        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=25)
        at.session_state["intro_done"] = True
        at.session_state["user_profile"] = {
            "authenticated": True,
            "is_guest": True,
            "auth_method": "guest",
            "display_name": "Guest Explorer",
            "avatar_letter": "G",
        }
        at.session_state["nav_view"] = "🏠 Product Explorer & Storefront"
        at.session_state["sidebar_nav_radio"] = "🏠 Product Explorer & Storefront"
        at.run()
        self.assertFalse(at.exception)

        # Click top-right Install app -> opens Install App page
        at.button(key="tb_btn_dl_auth").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["nav_view"], "📲 Install App")

        # Click Install app again -> toggles back to Home
        at.button(key="tb_btn_dl_auth").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["nav_view"], "🏠 Product Explorer & Storefront")

        # Click top-right Profile avatar -> opens Sign In / Profile
        at.button(key="tb_btn_avatar").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["nav_view"], "🔐 Sign In / Profile")
        self.assertTrue(any(b.key == "btn_guest_close_profile" for b in at.button))

        # Click top-right Profile avatar a second time -> closes Profile back to Home
        at.button(key="tb_btn_avatar").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["nav_view"], "🏠 Product Explorer & Storefront")


if __name__ == "__main__":
    unittest.main()
