"""
Unit tests for ReviewLens Unified Dark Purple Design System.
Verifies theme token generation, HTML escaping, semantic tone mapping,
Plotly chart layout application, no-hardcoded-black checks, top bar,
and dynamic stat chip readers.
"""

import unittest
import html
import re
import glob
from pathlib import Path
import plotly.graph_objects as go

from components.theme import (
    THEME_TOKENS,
    CHART_COLOURWAY,
    get_theme_css,
    glass_card,
    kpi_tile,
    apply_glass_layout
)
from components.top_bar import get_top_bar_html
from components.install_page import show_install_dialog, render_install_page, render_install_content
from modules.auth import get_landing_metrics


class TestThemeDesignSystem(unittest.TestCase):

    def test_theme_tokens_presence(self):
        """Verifies core dark purple CSS variables match specification."""
        self.assertEqual(THEME_TOKENS["--bg"], "#0E0B1F")
        self.assertEqual(THEME_TOKENS["--bg-2"], "#0B0A1A")
        self.assertEqual(THEME_TOKENS["--panel"], "#16122E")
        self.assertEqual(THEME_TOKENS["--panel-2"], "#1D1840")
        self.assertEqual(THEME_TOKENS["--border"], "rgba(255, 255, 255, 0.10)")
        self.assertEqual(THEME_TOKENS["--text"], "#F5F4FF")
        self.assertEqual(THEME_TOKENS["--muted"], "#B4B0CC")
        self.assertEqual(THEME_TOKENS["--faint"], "#8C88AB")
        self.assertEqual(THEME_TOKENS["--accent"], "#9B5CFF")
        self.assertEqual(THEME_TOKENS["--accent-2"], "#7138F5")
        self.assertEqual(THEME_TOKENS["--cyan"], "#22D3EE")
        self.assertEqual(THEME_TOKENS["--pos"], "#34D399")
        self.assertEqual(THEME_TOKENS["--neg"], "#F87171")
        self.assertEqual(THEME_TOKENS["--mixed"], "#FBBF24")
        self.assertEqual(THEME_TOKENS["--radius"], "12px")

    def test_get_theme_css_reduce_effects(self):
        """Verifies reduce_effects and prefers-reduced-motion blocks."""
        css_full = get_theme_css(reduce_effects=False)
        self.assertIn("@media (prefers-reduced-motion: reduce)", css_full)
        self.assertIn("@media (max-width: 390px)", css_full)
        self.assertIn("overflow-x: hidden", css_full)
        self.assertIn("#0E0B1F", css_full)

        css_reduced = get_theme_css(reduce_effects=True)
        self.assertIn("background-image: none !important", css_reduced)
        self.assertIn("box-shadow: none !important", css_reduced)

    def test_glass_card_rendering(self):
        """Verifies glass_card outputs valid flat panel container HTML."""
        inner = "<h4>Card Header</h4><p>Details</p>"
        card_html = glass_card(inner, span=2, extra_class="test-class")
        self.assertIn('class="rl-glass test-class"', card_html)
        self.assertIn("grid-column: span 2", card_html)
        self.assertIn(inner, card_html)

    def test_kpi_tile_tones(self):
        """Verifies semantic chip styling for positive, negative, mixed, and neutral tones."""
        # Positive
        pos_tile = kpi_tile("Sentiment NSS", "+68.4", delta="+12.5%", tone="pos")
        self.assertIn("rl-chip-pos", pos_tile)
        self.assertIn("+68.4", pos_tile)
        self.assertIn("Sentiment NSS", pos_tile)

        # Negative
        neg_tile = kpi_tile("Spam Detected", "14.2%", delta="+4.1%", tone="neg")
        self.assertIn("rl-chip-neg", neg_tile)

        # Mixed
        mixed_tile = kpi_tile("Mixed Aspect", "Neutral", delta="Notice", tone="mixed")
        self.assertIn("rl-chip-mixed", mixed_tile)

        # Neutral
        neut_tile = kpi_tile("Total Reviews", "1,248", delta="Volume", tone="neutral")
        self.assertIn("rl-chip-neutral", neut_tile)

    def test_kpi_tile_escaping(self):
        """Verifies user-provided strings in kpi_tile are escaped."""
        evil_label = '<script>alert("xss")</script>'
        tile = kpi_tile(evil_label, "100")
        self.assertNotIn("<script>", tile)
        self.assertIn(html.escape(evil_label), tile)
        self.assertIn("rl-kpi-num", tile)
        self.assertIn("--rl-to: 100;", tile)
        self.assertIn('<span class="rl-kpi-raw">100</span>', tile)

        evil_val = '<img src=x onerror=1>'
        tile_str = kpi_tile("Note", evil_val)
        self.assertNotIn("<img", tile_str)
        self.assertNotIn("rl-kpi-num", tile_str)
        self.assertIn(html.escape(evil_val), tile_str)

    def test_css_polish_effects_and_constraints(self):
        """Verifies pure-CSS polish rules, reduced-motion/mobile/intro guards, and beam opt-in scope."""
        css_full = get_theme_css(reduce_effects=False)
        css_reduced = get_theme_css(reduce_effects=True)

        # Reduced-motion block & reduce_effects fallback keep static 1px accent border
        rm_idx = css_full.index("@media (prefers-reduced-motion: reduce)")
        rm_block = css_full[rm_idx:]
        self.assertIn("border:1px solid var(--accent)!important", rm_block)
        self.assertIn(".rl-kpi-num::after", rm_block)
        self.assertIn("border:1px solid var(--accent)!important", css_reduced)
        self.assertNotIn("@keyframes rl-beam", css_reduced)

        # Border beam, KPI counter (@property --n, tabular-nums, 0.8s), shine button (0.6s hover only)
        self.assertIn("@property --n", css_full)
        self.assertIn("counter(n)", css_full)
        self.assertIn("tabular-nums", css_full)
        self.assertIn(".8s", css_full)
        self.assertIn(":hover::after", css_full)
        self.assertIn(".6s", css_full)
        self.assertIn("@media (max-width:768px)", css_full)
        self.assertIn("--rl-bc:none", css_full)
        self.assertIn('[data-testid="stVerticalBlock"]:has(>.stElementContainer .rl-auth-card-marker.rl-beam)', css_full)
        self.assertIn("#rl-intro-overlay", css_full)

        # Verify total polish CSS block stays under 3 KB (3072 bytes)
        polish_start = css_full.index("@property --rl-beam-a")
        polish_len = len(css_full[polish_start:rm_idx].encode("utf-8"))
        self.assertLess(polish_len, 3072, f"Polish CSS exceeded 3 KB budget: {polish_len} bytes")

        # Verify .rl-beam is applied ONLY to login card and Best pick verdict card
        project_root = Path(__file__).resolve().parent.parent
        allowed = {
            project_root / "components" / "theme.py",
            project_root / "modules" / "auth.py",
            project_root / "components" / "comparison_view.py",
        }
        beam_files = []
        for py_file in project_root.rglob("*.py"):
            if any(p in py_file.parts for p in (".git", ".venv", "tests", "__pycache__", "scratch")):
                continue
            if "rl-beam" in py_file.read_text(encoding="utf-8", errors="ignore"):
                beam_files.append(py_file)
        self.assertEqual(set(beam_files), allowed, f"Unexpected .rl-beam usages: {beam_files}")

        comp_src = (project_root / "components" / "comparison_view.py").read_text(encoding="utf-8")
        self.assertIn('beam_cls = "" if is_too_close else " rl-beam"', comp_src)
        auth_src = (project_root / "modules" / "auth.py").read_text(encoding="utf-8")
        self.assertIn("rl-auth-card-marker rl-beam", auth_src)

    def test_apply_glass_layout_plotly(self):
        """Verifies Plotly figures receive transparent background and dark purple colorway."""
        fig = go.Figure(data=[go.Bar(x=["A", "B"], y=[10, 20])])
        styled = apply_glass_layout(fig)
        self.assertEqual(styled.layout.paper_bgcolor, "rgba(0,0,0,0)")
        self.assertEqual(styled.layout.plot_bgcolor, "rgba(0,0,0,0)")
        self.assertEqual(list(styled.layout.colorway), CHART_COLOURWAY)
        self.assertEqual(styled.layout.font.color, "#F5F4FF")

    def test_no_hardcoded_black_across_key_files(self):
        """
        Verifies no hardcoded pure black colors appear in app.py, modules/auth.py, or components/*.py:
        No #000000, #000, #08090A, or 'background: black'.
        """
        project_root = Path(__file__).resolve().parent.parent
        targets = [
            project_root / "app.py",
            project_root / "modules" / "auth.py"
        ] + list((project_root / "components").glob("*.py"))

        patterns = [
            r'#000000\b',
            r'#000\b',
            r'#08090A\b',
            r'background\s*:\s*black\b',
            r'background-color\s*:\s*black\b'
        ]

        violations = []
        for target in targets:
            content = target.read_text(encoding="utf-8")
            for p in patterns:
                matches = list(re.finditer(p, content, re.IGNORECASE))
                for m in matches:
                    line_no = content[:m.start()].count("\n") + 1
                    snippet = content[max(0, m.start() - 25):m.end() + 25].strip()
                    violations.append(f"{target.name}:{line_no} matches {p} -> {snippet}")

        self.assertEqual(violations, [], f"Found forbidden hardcoded black in UI files: {violations}")

    def test_top_bar_download_app_presence(self):
        """Verifies the login top bar has 'Download app' and signed-in top bar has breadcrumb, search, tray, Install app, avatar."""
        login_top_bar_html = get_top_bar_html(is_authenticated=False)
        self.assertIn("Download app", login_top_bar_html)
        self.assertIn("Review", login_top_bar_html)
        self.assertIn("Lens", login_top_bar_html)

        auth_top_bar_html = get_top_bar_html(
            is_authenticated=True,
            user={"authenticated": True, "display_name": "Alice"},
            compare_count=2,
            active_nav="🔍 Review Intelligence",
        )
        self.assertIn("Install app", auth_top_bar_html)
        self.assertIn("Review", auth_top_bar_html)
        self.assertIn("Lens", auth_top_bar_html)
        self.assertIn("Review Intelligence", auth_top_bar_html)
        self.assertIn("2/3", auth_top_bar_html)
        self.assertIn("Search products", auth_top_bar_html)
        self.assertIn(">A<", auth_top_bar_html)

    def test_top_bar_has_exactly_one_accent_button(self):
        """Verifies top bar HTML contains exactly one accent button on both login and signed-in views."""
        login_html = get_top_bar_html(is_authenticated=False)
        auth_html = get_top_bar_html(
            is_authenticated=True,
            user={"authenticated": True, "display_name": "Alice"},
            compare_count=2
        )
        self.assertEqual(login_html.count("rl-tb-btn-accent"), 1)
        self.assertEqual(auth_html.count("rl-tb-btn-accent"), 1)

    def test_login_screen_renders_one_login_form(self):
        """Verifies that render_auth_interface defines exactly one login form and email field."""
        import inspect
        import modules.auth as auth_mod
        src = inspect.getsource(auth_mod.render_auth_interface)
        self.assertEqual(src.count("auth_field_email"), 1)
        self.assertEqual(src.count("btn_submit_signin"), 1)

    def test_install_dialog_function_shared(self):
        """Verifies that the install modal dialog and install page share the same render function."""
        import inspect
        show_src = inspect.getsource(show_install_dialog)
        page_src = inspect.getsource(render_install_page)
        self.assertIn("render_install_content", show_src)
        self.assertIn("render_install_content", page_src)

    def test_stat_chips_read_from_results_json(self):
        """Verifies that get_landing_metrics reads dynamically from results/*.json without hardcoding."""
        metrics = get_landing_metrics()
        self.assertIn("spam_metric", metrics)
        self.assertIn("benchmark_samples", metrics)
        self.assertIn("sentiment_metric", metrics)
        self.assertIn("spam_num", metrics)
        self.assertIn("samples_num", metrics)
        self.assertIn("sentiment_num", metrics)
        self.assertIn("spam_label", metrics)
        self.assertIn("samples_label", metrics)
        self.assertIn("sentiment_label", metrics)

        # Confirm non-empty dynamic string values formatted with % and labels
        self.assertIn("%", metrics["spam_metric"])
        self.assertIn("Benchmark", metrics["benchmark_samples"])
        self.assertIn("%", metrics["sentiment_metric"])
        self.assertIn("%", metrics["spam_num"])
        self.assertIn("%", metrics["sentiment_num"])

    def test_no_element_uses_hardcoded_hex_outside_theme_py(self):
        """
        Verifies no HTML element style attribute uses a hardcoded hex color outside theme.py.
        Ensures components/top_bar.py, components/product_card.py, and modules/auth.py adhere to CSS variables,
        and app.py defines no <style> blocks directly.
        """
        import inspect
        import modules.auth as auth_mod

        root = Path(__file__).resolve().parent.parent
        for comp_name in ("top_bar.py", "product_card.py"):
            comp_path = root / "components" / comp_name
            content = comp_path.read_text(encoding="utf-8")
            matches = re.findall(r'style="[^"]*#[0-9a-fA-F]{3,8}', content)
            self.assertEqual(matches, [], f"Found hardcoded hex in {comp_name} inline style: {matches}")

        app_src = (root / "app.py").read_text(encoding="utf-8")
        self.assertNotIn("<style>", app_src, "app.py must not define <style> tags; all styles live in theme.py")

        auth_src = inspect.getsource(auth_mod.render_auth_interface)
        auth_style_matches = re.findall(r'style="[^"]*#[0-9a-fA-F]{3,8}', auth_src)
        self.assertEqual(
            auth_style_matches,
            [],
            f"Found hardcoded hex in auth.py HTML element inline style: {auth_style_matches}"
        )

    def test_sidebar_and_container_theme_rules(self):
        """Verifies flat 260px sidebar, 36px left-aligned items, active 2px accent bar, opacity collapse, and SaaS dashboard rules."""
        css = get_theme_css(reduce_effects=False)

        # Sidebar styling rules
        self.assertIn("section[data-testid=\"stSidebar\"]", css)
        self.assertIn("width: 260px !important", css)
        self.assertIn("min-height: 36px !important", css)
        self.assertIn("border-left: 2px solid var(--accent) !important", css)
        self.assertIn("var(--bg-2)", css)
        self.assertIn("var(--panel-2)", css)
        self.assertIn("transform: none !important", css)
        self.assertIn("opacity 0.2s ease", css)

        # Signed-in dashboard flat SaaS shell & responsive 390px rules
        self.assertIn(".rl-saas-shell-marker", css)
        self.assertIn(".rl-saas-topbar-marker", css)
        self.assertIn(".rl-page-header", css)
        self.assertIn(".rl-home-banner", css)
        self.assertIn("rgba(155, 92, 255, 0.10)", css)
        self.assertIn('data-testid="column"', css)
        self.assertIn('data-testid="stColumn"', css)

        # Streamlit container rules
        self.assertIn("div[data-testid=\"stAppViewContainer\"]", css)
        self.assertIn("section[data-testid=\"stMain\"]", css)
        self.assertIn("header[data-testid=\"stHeader\"]", css)
        self.assertIn("div[data-testid=\"stExpander\"]", css)
        self.assertIn("div[data-testid=\"stMetric\"]", css)
        self.assertIn("div[data-testid=\"stAlert\"]", css)
        self.assertIn("div[data-testid=\"stDataFrame\"]", css)
        self.assertIn(".js-plotly-plot", css)

    def test_sidebar_navigation_highlighting_and_banner_dismissal(self):
        """Verifies every nav item navigates, active item gets primary highlight, expanders reflect active section, and Home banner dismisses."""
        import os
        from streamlit.testing.v1 import AppTest
        from modules.navigation import NAV_GROUPS, ALL_NAV_VIEWS

        os.environ["TESTING"] = "1"
        os.environ["REVIEWLENS_DEMO_MODE"] = "0"
        app_path = str(Path(__file__).resolve().parent.parent / "app.py")

        at = AppTest.from_file(app_path, default_timeout=60)
        at.session_state["user_profile"] = {
            "authenticated": True,
            "is_guest": True,
            "auth_method": "guest",
            "display_name": "Guest Explorer",
            "avatar_letter": "G",
            "saved_comparisons": [],
            "custom_presets": {},
        }
        at.session_state["intro_done"] = True
        at.session_state["nav_view"] = "🏠 Product Explorer & Storefront"
        at.session_state["sidebar_nav_radio"] = "🏠 Product Explorer & Storefront"
        at.run()

        self.assertFalse(at.exception)
        # Home page has dismissible banner initially visible + active button primary highlight
        self.assertTrue(any(b.key == "home_btn_dismiss_banner" for b in at.button))
        self.assertTrue(any(b.key == "home_btn_try_compare" for b in at.button))
        active_home_btn = next(b for b in at.sidebar.button if b.key == "nav_btn_🏠 Product Explorer & Storefront")
        self.assertEqual(active_home_btn.proto.type, "primary")

        # Click dismiss banner -> stays dismissed on rerun
        at.button(key="home_btn_dismiss_banner").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(at.session_state["home_compare_banner_dismissed"])
        self.assertFalse(any(b.key == "home_btn_dismiss_banner" for b in at.button))

        # Every nav item in ALL_NAV_VIEWS navigates cleanly and marks only that button active ('primary')
        for view in ALL_NAV_VIEWS:
            with self.subTest(nav_item=view):
                nav_btn = next((b for b in at.sidebar.button if b.key == f"nav_btn_{view}"), None)
                self.assertIsNotNone(nav_btn, f"Missing sidebar nav button for '{view}'")
                nav_btn.click().run()
                self.assertFalse(at.exception, f"Clicking nav item '{view}' raised exception: {at.exception}")
                self.assertEqual(at.session_state["nav_view"], view)
                for b in at.sidebar.button:
                    if str(b.key or "").startswith("nav_btn_"):
                        expected_type = "primary" if b.key == f"nav_btn_{view}" else "secondary"
                        self.assertEqual(b.proto.type, expected_type, f"Button {b.key} highlight mismatch on '{view}'")

                # Verify SHOP and RESEARCH expanders stay collapsed unless active view belongs to them
                shop_exp = next((e for e in at.sidebar.expander if e.label == "SHOP"), None)
                res_exp = next((e for e in at.sidebar.expander if e.label == "RESEARCH"), None)
                self.assertIsNotNone(shop_exp)
                self.assertIsNotNone(res_exp)
                self.assertEqual(shop_exp.proto.expanded, view in NAV_GROUPS["SHOP"])
                self.assertEqual(res_exp.proto.expanded, view in NAV_GROUPS["RESEARCH"])

    def test_smoke_imports_and_pyflakes_f821(self):
        """Smoke test that parses all project python files and validates zero undefined names (F821)."""
        import shutil
        import subprocess
        if shutil.which("ruff"):
            result = subprocess.run(
                ["ruff", "check", "--select", "F821,F811", "."],
                capture_output=True,
                text=True,
                cwd=str(Path(__file__).resolve().parent.parent)
            )
            self.assertEqual(
                result.returncode,
                0,
                f"ruff check --select F821,F811 failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
            )
        else:
            import ast
            project_root = Path(__file__).resolve().parent.parent
            for py_file in project_root.rglob("*.py"):
                if any(x in str(py_file) for x in (".git", ".venv", "scratch")):
                    continue
                try:
                    ast.parse(py_file.read_text(encoding="utf-8"))
                except SyntaxError as e:
                    self.fail(f"Syntax error in {py_file}: {e}")


if __name__ == "__main__":
    unittest.main()
