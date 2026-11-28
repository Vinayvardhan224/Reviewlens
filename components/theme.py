"""
ReviewLens Unified Dark Purple Design System.
Defines centralized CSS variables, panel components, KPI tile builders,
and Plotly chart themes for a cohesive dark purple aesthetic (--bg: #0E0B1F).
"""

import html
from typing import Any, Dict, Optional, Union
import streamlit as st

# Central theme tokens conforming to ReviewLens dark purple specifications
THEME_TOKENS: Dict[str, str] = {
    "--bg": "#0E0B1F",
    "--bg-2": "#0B0A1A",
    "--panel": "#16122E",
    "--panel-2": "#1D1840",
    "--border": "rgba(255, 255, 255, 0.10)",
    "--border-strong": "rgba(255, 255, 255, 0.16)",
    "--border-hover": "rgba(155, 92, 255, 0.55)",
    "--text": "#F5F4FF",
    "--muted": "#B4B0CC",
    "--faint": "#8C88AB",
    "--accent": "#9B5CFF",
    "--accent-2": "#7138F5",
    "--cyan": "#22D3EE",
    "--pos": "#34D399",
    "--neg": "#F87171",
    "--mixed": "#FBBF24",
    "--radius": "12px",
}

CHART_COLOURWAY = ["#9B5CFF", "#7138F5", "#22D3EE", "#34D399", "#FBBF24", "#F87171"]


def get_theme_css(reduce_effects: bool = False) -> str:
    """
    Generates the unified global stylesheet for ReviewLens adhering to the
    dark purple design system (--bg: #0E0B1F).
    Supports reduce_effects toggle: removes glows, dot grid, blur, and animations.
    """
    if reduce_effects:
        bg_effects = """
            background-color: var(--bg) !important;
            background-image: none !important;
        """
        box_shadow_rule = "box-shadow: none !important;"
        anim_rule = """
            animation: none !important;
            transition: none !important;
        """
        hero_glow = "background-image: none !important;"
        card_glow = "box-shadow: none !important;"
    else:
        bg_effects = """
            background-color: var(--bg) !important;
            background-image:
                radial-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),
                radial-gradient(900px 500px at 50% -8%, rgba(155, 92, 255, 0.22), transparent 70%),
                radial-gradient(700px 420px at 90% 105%, rgba(34, 211, 238, 0.08), transparent 70%) !important;
            background-size: 24px 24px, 100% 100%, 100% 100% !important;
            background-position: 0 0, center top, right bottom !important;
            background-attachment: fixed !important;
        """
        box_shadow_rule = "box-shadow: 0 8px 24px rgba(11, 10, 26, 0.45) !important;"
        anim_rule = ""
        hero_glow = "background-image: radial-gradient(circle at 50% 0%, rgba(155, 92, 255, 0.16) 0%, transparent 70%) !important;"
        card_glow = "box-shadow: 0 16px 40px rgba(11, 10, 26, 0.6), 0 0 24px rgba(155, 92, 255, 0.12) !important;"

    return f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

        :root {{
            --bg: #0E0B1F;
            --bg-2: #0B0A1A;
            --panel: #16122E;
            --panel-2: #1D1840;
            --border: rgba(255, 255, 255, 0.10);
            --border-strong: rgba(255, 255, 255, 0.16);
            --border-hover: rgba(155, 92, 255, 0.55);
            --text: #F5F4FF;
            --muted: #B4B0CC;
            --faint: #8C88AB;
            --accent: #9B5CFF;
            --accent-2: #7138F5;
            --cyan: #22D3EE;
            --pos: #34D399;
            --neg: #F87171;
            --mixed: #FBBF24;
            --radius: 12px;
            --blur: 0px;

            /* Backward compatibility aliases */
            --bg2: #0B0A1A;
            --glass: #16122E;
            --glass-strong: #1D1840;
            --primary: #9B5CFF;
            --primary-2: #7138F5;
        }}

        /* Base Typography and Container Backgrounds (Dark Purple, Never Plain Black) */
        html, body, [class*="css"], .stApp,
        div[data-testid="stAppViewContainer"],
        section[data-testid="stMain"],
        div[data-testid="stMain"],
        .main .block-container {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
            color: var(--text) !important;
            {bg_effects}
            font-size: 14.5px;
            line-height: 1.5;
        }}

        /* Transparent Streamlit Header */
        header[data-testid="stHeader"],
        div[data-testid="stHeader"] {{
            background: transparent !important;
            background-color: transparent !important;
        }}

        /* Headings: tight letter-spacing (-0.02em) */
        h1, h2, h3, h4, h5, h6 {{
            color: #FFFFFF !important;
            letter-spacing: -0.02em !important;
            font-weight: 700 !important;
        }}
        h1 {{ font-size: 1.85rem !important; }}
        h2 {{ font-size: 1.45rem !important; }}
        h3 {{ font-size: 1.15rem !important; }}

        /* Text Contrast & Scale (body text >= 4.5:1) */
        p, span, label, div {{
            color: var(--text);
        }}
        .stCaption, caption {{
            color: var(--muted) !important;
            font-size: 0.82rem !important;
        }}

        /* ====================================================
           UNIFIED DARK PURPLE PANELS & TILES
           ==================================================== */
        .rl-glass {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            {box_shadow_rule}
            padding: 1.15rem !important;
            color: var(--text) !important;
            transition: border-color 0.15s ease, background 0.15s ease !important;
            position: relative;
            margin-bottom: 0.85rem;
            backdrop-filter: none !important;
            -webkit-backdrop-filter: none !important;
        }}

        .rl-glass:hover {{
            border-color: var(--border-hover) !important;
            background: var(--panel-2) !important;
        }}

        .rl-glass-strong {{
            background: var(--panel-2) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: var(--radius) !important;
            {box_shadow_rule}
            padding: 1.25rem !important;
            color: var(--text) !important;
            margin-bottom: 0.95rem;
            backdrop-filter: none !important;
            -webkit-backdrop-filter: none !important;
        }}

        .rl-tile-title {{
            font-size: 11px !important;
            font-weight: 600 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.08em !important;
            color: var(--muted) !important;
            margin: 0 0 0.4rem 0 !important;
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }}

        .rl-section-title {{
            font-size: 1.15rem !important;
            font-weight: 700 !important;
            color: #FFFFFF !important;
            letter-spacing: -0.02em !important;
            margin: 0 0 0.75rem 0 !important;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}

        .rl-kpi {{
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            min-height: 86px;
        }}
        .rl-kpi-value {{
            font-size: 1.85rem !important;
            font-weight: 700 !important;
            color: #FFFFFF !important;
            line-height: 1.15 !important;
            font-variant-numeric: tabular-nums !important;
            letter-spacing: -0.02em !important;
        }}
        .rl-kpi-label {{
            font-size: 11px !important;
            font-weight: 600 !important;
            color: var(--muted) !important;
            text-transform: uppercase !important;
            letter-spacing: 0.08em !important;
            margin-bottom: 0.25rem !important;
        }}
        .rl-kpi-sub {{
            font-size: 0.76rem !important;
            color: var(--muted) !important;
            margin-top: 0.35rem !important;
            display: flex;
            align-items: center;
            gap: 0.4rem;
        }}

        /* Semantic Chips with meaning only */
        .rl-chip {{
            display: inline-flex;
            align-items: center;
            gap: 0.3rem;
            font-size: 11px !important;
            font-weight: 600 !important;
            border-radius: 9999px !important;
            padding: 0.15rem 0.55rem !important;
            line-height: 1.2 !important;
            white-space: nowrap;
        }}
        .rl-chip-pos {{
            color: var(--pos) !important;
            background: rgba(52, 211, 153, 0.12) !important;
            border: 1px solid rgba(52, 211, 153, 0.35) !important;
        }}
        .rl-chip-neg {{
            color: var(--neg) !important;
            background: rgba(248, 113, 113, 0.12) !important;
            border: 1px solid rgba(248, 113, 113, 0.35) !important;
        }}
        .rl-chip-mixed {{
            color: var(--mixed) !important;
            background: rgba(251, 191, 36, 0.12) !important;
            border: 1px solid rgba(251, 191, 36, 0.35) !important;
        }}
        .rl-chip-neutral {{
            color: var(--muted) !important;
            background: rgba(255, 255, 255, 0.05) !important;
            border: 1px solid var(--border) !important;
        }}

        /* Metric cards and panels styled with dark purple design */
        .metric-card, .topic-card, .aspect-card, .layer-card, .spec-box {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 1.15rem !important;
            {box_shadow_rule}
            margin-bottom: 0.85rem !important;
            transition: border-color 0.15s ease !important;
            backdrop-filter: none !important;
            -webkit-backdrop-filter: none !important;
        }}
        .metric-card:hover, .topic-card:hover, .aspect-card:hover {{
            border-color: var(--border-hover) !important;
        }}
        .metric-card .metric-label {{
            font-size: 11px !important;
            text-transform: uppercase !important;
            letter-spacing: 0.08em !important;
            color: var(--muted) !important;
            font-weight: 600 !important;
            margin-bottom: 0.25rem !important;
        }}
        .metric-card .metric-value {{
            font-size: 1.75rem !important;
            font-weight: 700 !important;
            color: #FFFFFF !important;
            line-height: 1.2 !important;
            font-variant-numeric: tabular-nums !important;
        }}
        .metric-card .metric-sub {{
            font-size: 0.76rem !important;
            color: var(--muted) !important;
            margin-top: 0.35rem !important;
        }}

        .metric-card-orange {{ border-left: 3px solid var(--mixed) !important; }}
        .metric-card-green {{ border-left: 3px solid var(--pos) !important; }}
        .metric-card-purple {{ border-left: 3px solid var(--accent) !important; }}

        .hero-banner {{
            background: var(--panel) !important;
            {hero_glow}
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 1.8rem 2rem !important;
            color: #FFFFFF !important;
            margin-bottom: 1.25rem !important;
            position: relative;
        }}

        .provenance-banner {{
            background: var(--panel-2) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 0.75rem 1rem !important;
            color: var(--muted) !important;
            font-size: 0.82rem !important;
            margin-bottom: 1rem !important;
            display: flex;
            align-items: center;
            gap: 0.8rem;
        }}

        .topic-pill {{
            display: inline-block;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid var(--border);
            color: var(--text);
            font-size: 11px;
            font-weight: 600;
            padding: 0.2rem 0.6rem;
            border-radius: 9999px;
            margin-right: 0.35rem;
            margin-bottom: 0.35rem;
            transition: border-color 0.15s ease;
        }}
        .topic-pill:hover {{
            border-color: var(--border-hover);
            color: #FFFFFF;
        }}

        .fig-tag {{
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 10.5px !important;
            font-weight: 700 !important;
            letter-spacing: 0.08em !important;
            color: var(--muted) !important;
            background: rgba(255, 255, 255, 0.05) !important;
            border: 1px solid var(--border) !important;
            padding: 0.15rem 0.5rem !important;
            border-radius: 4px !important;
            display: inline-block !important;
            margin-bottom: 0.45rem !important;
            text-transform: uppercase !important;
        }}

        .mono-badge {{
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 11px !important;
            padding: 0.15rem 0.5rem !important;
            border-radius: 4px !important;
            background: rgba(255, 255, 255, 0.05) !important;
            border: 1px solid var(--border) !important;
            color: var(--text) !important;
        }}

        .strength-card {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-left: 3px solid var(--pos) !important;
            border-radius: var(--radius) !important;
            padding: 0.95rem 1.1rem !important;
            margin-bottom: 0.75rem !important;
        }}
        .strength-card .strength-title {{
            font-size: 0.88rem !important;
            font-weight: 700 !important;
            color: var(--pos) !important;
            margin-bottom: 0.25rem !important;
        }}
        .strength-card .strength-quote {{
            font-size: 0.82rem !important;
            color: var(--text) !important;
            font-style: italic !important;
            line-height: 1.5 !important;
        }}

        .painpoint-card {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-left: 3px solid var(--neg) !important;
            border-radius: var(--radius) !important;
            padding: 0.95rem 1.1rem !important;
            margin-bottom: 0.75rem !important;
        }}
        .painpoint-card .painpoint-title {{
            font-size: 0.88rem !important;
            font-weight: 700 !important;
            color: var(--neg) !important;
            margin-bottom: 0.25rem !important;
        }}
        .painpoint-card .painpoint-quote {{
            font-size: 0.82rem !important;
            color: var(--text) !important;
            font-style: italic !important;
            line-height: 1.5 !important;
        }}

        /* ====================================================
           SIDEBAR: LEFT-ALIGNED ITEMS, --bg-2 WITH 1px BORDER
           ==================================================== */
        div[data-testid="stSidebarNav"],
        ul[data-testid="stSidebarNavItems"],
        div[data-testid="stSidebarNavSeparator"],
        [data-testid="stSidebarNav"] *,
        nav[data-testid="stSidebarNav"] {{
            display: none !important;
        }}

        section[data-testid="stSidebar"],
        [data-testid="stSidebar"] {{
            background-color: var(--bg-2) !important;
            background: var(--bg-2) !important;
            border-right: 1px solid var(--border) !important;
            box-shadow: none !important;
            backdrop-filter: none !important;
            -webkit-backdrop-filter: none !important;
        }}

        section[data-testid="stSidebar"] .block-container {{
            padding-top: 1.2rem !important;
            padding-bottom: 2rem !important;
            background: transparent !important;
        }}

        /* Sidebar Section Labels: small uppercase --faint */
        .sidebar-section-label {{
            font-size: 11px !important;
            font-weight: 700 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.08em !important;
            color: var(--faint) !important;
            margin: 0.8rem 0 0.35rem 0.2rem !important;
        }}

        /* Radio Navigation and Sidebar Buttons: Left-aligned, 40px height */
        div[data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child {{
            display: none !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label {{
            background: transparent !important;
            border: 1px solid transparent !important;
            border-radius: var(--radius) !important;
            padding: 0.5rem 0.75rem !important;
            margin-bottom: 0.25rem !important;
            color: var(--muted) !important;
            font-weight: 500 !important;
            font-size: 13.5px !important;
            transition: background 0.15s ease, color 0.15s ease !important;
            cursor: pointer !important;
            display: flex !important;
            align-items: center !important;
            justify-content: flex-start !important;
            text-align: left !important;
            min-height: 40px !important;
            height: 40px !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label:hover {{
            background: var(--panel) !important;
            border-color: var(--border) !important;
            color: var(--text) !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label[data-checked="true"],
        div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {{
            background: var(--panel-2) !important;
            border: 1px solid var(--border-strong) !important;
            border-left: 2px solid var(--accent) !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}

        /* Sidebar nav buttons */
        section[data-testid="stSidebar"] div[data-testid="stButton"] button[kind="primary"] {{
            background: var(--panel-2) !important;
            border: 1px solid var(--border-strong) !important;
            border-left: 2px solid var(--accent) !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
            box-shadow: none !important;
            min-height: 40px !important;
            height: 40px !important;
            text-align: left !important;
            justify-content: flex-start !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button:not([kind="primary"]) {{
            background: transparent !important;
            border: 1px solid transparent !important;
            color: var(--muted) !important;
            box-shadow: none !important;
            text-align: left !important;
            justify-content: flex-start !important;
            min-height: 40px !important;
            height: 40px !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button:not([kind="primary"]):hover {{
            background: var(--panel) !important;
            border-color: var(--border) !important;
            color: var(--text) !important;
        }}

        /* ====================================================
           FORM CONTROLS & BUTTONS: --panel-2, 1px --border, ACCENT FOCUS RING
           ==================================================== */
        div[data-testid="stTextInput"] input,
        div[data-testid="stTextArea"] textarea,
        div[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
        div[data-testid="stNumberInput"] input {{
            background: var(--panel-2) !important;
            background-color: var(--panel-2) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            color: var(--text) !important;
            font-family: inherit !important;
            min-height: 40px !important;
            font-size: 14.5px !important;
            transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
        }}
        div[data-testid="stTextInput"] input:focus,
        div[data-testid="stTextArea"] textarea:focus,
        div[data-testid="stSelectbox"] div[data-baseweb="select"] > div:focus-within,
        div[data-testid="stNumberInput"] input:focus {{
            border-color: var(--accent) !important;
            box-shadow: 0 0 0 1px var(--accent) !important;
        }}

        /* Buttons: 40px height desktop, 44px on mobile */
        .stButton > button,
        div[data-testid="stButton"] button,
        div[data-testid="stDownloadButton"] button {{
            min-height: 40px !important;
            border-radius: var(--radius) !important;
            font-weight: 600 !important;
            font-size: 14px !important;
            padding: 0.5rem 1rem !important;
            transition: all 0.15s ease !important;
            box-shadow: none !important;
        }}
        div[data-testid="stButton"] button[kind="primary"] {{
            background: var(--accent) !important;
            border: 1px solid var(--accent) !important;
            color: #FFFFFF !important;
        }}
        div[data-testid="stButton"] button[kind="primary"]:hover {{
            background: var(--accent-2) !important;
            border-color: var(--accent-2) !important;
        }}
        div[data-testid="stButton"] button[kind="secondary"],
        div[data-testid="stButton"] button:not([kind="primary"]),
        div[data-testid="stDownloadButton"] button {{
            background: transparent !important;
            border: 1px solid var(--border) !important;
            color: var(--text) !important;
        }}
        div[data-testid="stButton"] button[kind="secondary"]:hover,
        div[data-testid="stButton"] button:not([kind="primary"]):hover,
        div[data-testid="stDownloadButton"] button:hover {{
            background: var(--panel-2) !important;
            border-color: var(--border-hover) !important;
            color: #FFFFFF !important;
        }}

        /* Outlined Accent Button (e.g. Download App) */
        .btn-outlined-accent,
        div[data-testid="stButton"] button.btn-outlined-accent {{
            background: transparent !important;
            border: 1px solid var(--accent) !important;
            color: var(--accent) !important;
        }}
        .btn-outlined-accent:hover,
        div[data-testid="stButton"] button.btn-outlined-accent:hover {{
            background: rgba(155, 92, 255, 0.15) !important;
            border-color: var(--accent) !important;
            color: #FFFFFF !important;
        }}

        /* Streamlit Alerts & Toasts */
        div[data-testid="stAlert"] {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            box-shadow: none !important;
            color: var(--text) !important;
        }}
        div[data-testid="stToast"] {{
            background: var(--panel-2) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            color: var(--text) !important;
        }}

        /* Expanders & Tabs & DataFrames & Metrics */
        details, div[data-testid="stExpander"] {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 0.4rem 0.8rem !important;
            margin-bottom: 0.6rem !important;
        }}
        details summary {{
            color: var(--text) !important;
            font-weight: 600 !important;
        }}
        div[data-baseweb="tab-list"] {{
            background: transparent !important;
            border-bottom: 1px solid var(--border) !important;
        }}
        div[data-baseweb="tab"] {{
            color: var(--muted) !important;
            border-radius: var(--radius) var(--radius) 0 0 !important;
        }}
        div[data-baseweb="tab"][aria-selected="true"] {{
            color: #FFFFFF !important;
            border-bottom: 2px solid var(--accent) !important;
        }}
        div[data-testid="stDataFrame"], div[data-testid="stTable"] {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
        }}
        div[data-testid="stMetric"] {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 0.85rem 1rem !important;
        }}
        div[data-testid="stMetricValue"] {{
            color: #FFFFFF !important;
            font-variant-numeric: tabular-nums !important;
        }}
        div[data-testid="stMetricLabel"] {{
            color: var(--muted) !important;
            text-transform: uppercase !important;
            font-size: 11px !important;
            letter-spacing: 0.08em !important;
        }}

        /* Auth Card Container */
        .rl-auth-card,
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.rl-auth-card-marker) {{
            background: var(--panel) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: var(--radius) !important;
            {card_glow}
            padding: 2.2rem 1.8rem !important;
            max-width: 400px !important;
            width: 100% !important;
            margin: 0 auto !important;
        }}

        @media (min-width: 769px) {{
            div[data-testid="column"]:has(.rl-sticky-login-marker),
            div[data-testid="stColumn"]:has(.rl-sticky-login-marker),
            div[data-testid="column"]:has(.rl-sticky-login-marker) > div,
            div[data-testid="stColumn"]:has(.rl-sticky-login-marker) > div {{
                position: sticky !important;
                top: 2rem !important;
                align-self: flex-start !important;
                z-index: 10 !important;
            }}
        }}

        /* Slim Top Bar */
        .rl-top-bar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.6rem 0.4rem;
            margin-bottom: 1.25rem;
            border-bottom: 1px solid var(--border);
            min-height: 48px;
        }}
        .rl-top-bar-brand {{
            display: flex;
            align-items: center;
            gap: 0.6rem;
            text-decoration: none;
        }}
        .rl-star-logo {{
            width: 32px;
            height: 32px;
            border-radius: 8px;
            background: linear-gradient(135deg, var(--accent-2) 0%, var(--accent) 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 16px;
            color: #FFFFFF;
            box-shadow: 0 0 14px rgba(155, 92, 255, 0.4);
        }}
        .rl-brand-name {{
            font-size: 1.25rem;
            font-weight: 800;
            color: #FFFFFF;
            letter-spacing: -0.02em;
        }}
        .rl-brand-name span {{
            color: var(--accent);
        }}
        .rl-top-bar-actions {{
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }}

        /* ====================================================
           MOBILE RESPONSIVENESS (<= 768px & 390px)
           ==================================================== */
        @media (max-width: 768px) {{
            .block-container {{
                padding-left: 0.85rem !important;
                padding-right: 0.85rem !important;
                padding-top: 0.75rem !important;
                max-width: 100% !important;
            }}
            div[data-testid="stHorizontalBlock"]:not(:has(.rl-top-bar-brand)) {{
                flex-direction: column !important;
                flex-wrap: wrap !important;
                width: 100% !important;
                min-width: 0 !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) {{
                display: flex !important;
                flex-direction: row !important;
                align-items: center !important;
                flex-wrap: wrap !important;
                gap: 0.5rem !important;
            }}
            div[data-testid="column"]:not(:has(.rl-top-bar-brand)),
            div[data-testid="stColumn"]:not(:has(.rl-top-bar-brand)) {{
                width: 100% !important;
                flex: 1 1 100% !important;
                min-width: 0 !important;
                max-width: 100% !important;
                margin-bottom: 0.6rem !important;
            }}
            html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
                overflow-x: hidden !important;
                max-width: 100vw !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-sticky-login-marker) {{
                display: flex !important;
                flex-direction: column !important;
            }}
            div[data-testid="column"]:has(.rl-sticky-login-marker),
            div[data-testid="stColumn"]:has(.rl-sticky-login-marker) {{
                order: -1 !important;
                margin-bottom: 2rem !important;
            }}
            div[data-testid="column"]:has(.rl-landing-content),
            div[data-testid="stColumn"]:has(.rl-landing-content) {{
                order: 2 !important;
            }}
            .rl-kpi-value {{
                font-size: 1.55rem !important;
            }}
            .stButton > button,
            div[data-testid="stButton"] button {{
                width: 100% !important;
                min-height: 44px !important;
            }}
            /* iOS font zoom prevention: font >= 16px */
            div[data-testid="stTextInput"] input,
            div[data-testid="stTextArea"] textarea,
            div[data-testid="stSelectbox"] input,
            div[data-testid="stNumberInput"] input {{
                font-size: 16px !important;
                min-height: 44px !important;
            }}
            .rl-auth-card,
            div[data-testid="stVerticalBlockBorderWrapper"]:has(.rl-auth-card-marker) {{
                max-width: 100% !important;
                padding: 1.5rem 1rem !important;
            }}
            .rl-top-bar {{
                padding: 0.4rem 0.1rem;
            }}
        }}

        @media (max-width: 390px) {{
            .rl-glass, .rl-glass-strong {{
                padding: 0.9rem !important;
            }}
            html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
                overflow-x: hidden !important;
                max-width: 100vw !important;
            }}
        }}

        /* Accessibility: Prefers Reduced Motion */
        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
                scroll-behavior: auto !important;
            }}
        }}
    </style>
    """


def inject_theme(reduce_effects: Optional[bool] = None) -> None:
    """
    Renders the unified dark purple theme CSS into Streamlit.
    Automatically respects session state preference 'rl_reduce_effects'.
    """
    if reduce_effects is None:
        reduce_effects = bool(st.session_state.get("rl_reduce_effects", False))
    css = get_theme_css(reduce_effects=reduce_effects)
    st.markdown(css, unsafe_allow_html=True)


def glass_card(
    html_inner: str,
    span: int = 1,
    extra_class: str = "",
    style: str = ""
) -> str:
    """
    Wraps content inside a dark purple panel container (.rl-glass).
    Text inside html_inner should be appropriately escaped by callers.
    """
    classes = f"rl-glass {extra_class}".strip()
    custom_style = f"grid-column: span {span}; {style}".strip()
    return f'<div class="{classes}" style="{custom_style}">{html_inner}</div>'


def kpi_tile(
    label: str,
    value: Any,
    delta: Optional[str] = None,
    tone: str = "neutral",
    sublabel: Optional[str] = None
) -> str:
    """
    Builds a flat dark purple KPI tile with tabular number formatting and semantic chip.
    Tone: 'pos' (green), 'neg' (red), 'mixed' (amber), 'neutral' (muted).
    """
    esc_label = html.escape(str(label))
    esc_val = html.escape(str(value))

    tone_clean = str(tone).lower().strip()
    if tone_clean in ("pos", "positive", "good", "pass"):
        chip_cls = "rl-chip-pos"
        chip_icon = "▲ "
    elif tone_clean in ("neg", "negative", "bad", "spam"):
        chip_cls = "rl-chip-neg"
        chip_icon = "▼ "
    elif tone_clean in ("mixed", "warning", "amber", "neutral_tone"):
        chip_cls = "rl-chip-mixed"
        chip_icon = "● "
    else:
        chip_cls = "rl-chip-neutral"
        chip_icon = ""

    delta_html = ""
    if delta is not None:
        esc_delta = html.escape(str(delta))
        delta_html = f'<span class="rl-chip {chip_cls}">{chip_icon}{esc_delta}</span>'

    sub_html = ""
    if sublabel is not None:
        esc_sub = html.escape(str(sublabel))
        sub_html = f'<div class="rl-kpi-sub">{esc_sub}</div>'

    html_content = f"""
    <div class="rl-glass rl-kpi">
        <div>
            <div class="rl-kpi-label">{esc_label}</div>
            <div class="rl-kpi-value">{esc_val}</div>
        </div>
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; margin-top: 0.4rem;">
            {sub_html}
            {delta_html}
        </div>
    </div>
    """
    return html_content.strip()


def apply_glass_layout(fig: Any) -> Any:
    """
    Styles a Plotly figure to harmonize with the unified dark purple identity:
    - Transparent paper and plot background
    - Font family 'Inter' with #F5F4FF font color
    - Thin gridlines rgba(255, 255, 255, 0.06)
    - ReviewLens dark purple colorway
    - Dark purple panel hover labels with subtle border
    """
    if fig is None:
        return fig

    try:
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            colorway=CHART_COLOURWAY,
            font=dict(
                family="'Inter', -apple-system, sans-serif",
                color="#F5F4FF",
                size=12
            ),
            margin=dict(l=20, r=20, t=32, b=20),
            legend=dict(
                bgcolor="rgba(22, 18, 46, 0.8)",
                bordercolor="rgba(255, 255, 255, 0.10)",
                borderwidth=1,
                font=dict(family="'Inter', sans-serif", color="#F5F4FF", size=11)
            ),
            hoverlabel=dict(
                bgcolor="#1D1840",
                bordercolor="rgba(255, 255, 255, 0.16)",
                font=dict(family="'Inter', sans-serif", color="#FFFFFF", size=12)
            )
        )

        fig.update_xaxes(
            gridcolor="rgba(255, 255, 255, 0.06)",
            zerolinecolor="rgba(255, 255, 255, 0.1)",
            tickfont=dict(color="#B4B0CC", size=11)
        )
        fig.update_yaxes(
            gridcolor="rgba(255, 255, 255, 0.06)",
            zerolinecolor="rgba(255, 255, 255, 0.1)",
            tickfont=dict(color="#B4B0CC", size=11)
        )
    except Exception:
        pass

    return fig
