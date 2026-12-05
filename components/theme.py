"""
ReviewLens Unified Dark Purple Design System.
Defines centralized CSS variables, panel components, KPI tile builders,
and Plotly chart themes for a cohesive dark purple aesthetic (--bg: #0E0B1F).
"""

import html
import re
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

_BEAM_SEL = ':is(.rl-beam:not(.rl-auth-card-marker),[data-testid="stVerticalBlockBorderWrapper"]:has(.rl-auth-card-marker.rl-beam),[data-testid="stVerticalBlock"]:has(>.stElementContainer .rl-auth-card-marker.rl-beam))'
_POLISH_STATIC_CSS = (
    f':root{{--rl-bc:none}}{_BEAM_SEL}{{border:1px solid var(--accent)!important;background-image:none!important}}'
    '.rl-kpi-num::after,[data-testid="stButton"] button[kind="primary"]::after{content:none!important;animation:none!important}'
    '.rl-kpi-raw{opacity:1!important}'
)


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
        hero_glow = "background-image: none !important;"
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
        hero_glow = "background-image: radial-gradient(circle at 50% 0%, rgba(155, 92, 255, 0.16) 0%, transparent 70%) !important;"

    if reduce_effects:
        polish_css = _POLISH_STATIC_CSS
    else:
        polish_css = (
            '@property --rl-beam-a{syntax:"<angle>";initial-value:0deg;inherits:false}'
            '@property --n{syntax:"<integer>";initial-value:0;inherits:false}'
            '@keyframes rl-beam{to{--rl-beam-a:360deg}}'
            '@keyframes rl-kpi-c{to{--n:var(--rl-to)}}'
            '@keyframes rl-kpi-s{0%,99%{opacity:0}100%{opacity:1}}'
            '@keyframes rl-kpi-h{0%,99%{opacity:1}100%{opacity:0}}'
            f'{_BEAM_SEL}{{position:relative!important}}'
            f'{_BEAM_SEL}::before{{content:var(--rl-bc,"");position:absolute;inset:0;padding:1.5px;border-radius:inherit;background:conic-gradient(from var(--rl-beam-a),transparent 72%,rgba(155,92,255,.55) 86%,rgba(34,211,238,.25) 93%,transparent);-webkit-mask:linear-gradient(#fff 0 0) content-box,linear-gradient(#fff 0 0);-webkit-mask-composite:xor;mask-composite:exclude;pointer-events:none;z-index:2;animation:rl-beam 6s linear infinite var(--rl-id,0s)}}'
            '.rl-kpi-num{display:inline-grid;font-variant-numeric:tabular-nums!important;counter-reset:n var(--n,var(--rl-to));animation:rl-kpi-c .8s ease-out var(--rl-id,0s) 1 forwards}'
            '.rl-kpi-num::after{content:counter(n);grid-area:1/1;animation:rl-kpi-h .8s linear var(--rl-id,0s) 1 forwards}'
            '.rl-kpi-raw{grid-area:1/1;animation:rl-kpi-s .8s linear var(--rl-id,0s) 1 forwards}'
            '[data-testid="stButton"] button[kind="primary"]{position:relative!important;overflow:hidden!important}'
            '[data-testid="stButton"] button[kind="primary"]::after{content:"";position:absolute;inset:0;transform:translateX(-125%) skewX(-20deg);background:linear-gradient(90deg,transparent,rgba(255,255,255,.22),transparent);pointer-events:none}'
            '[data-testid="stButton"] button[kind="primary"]:hover::after{transform:translateX(125%) skewX(-20deg);transition:transform .6s ease}'
            '[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]::after{content:none!important}'
            '.stApp:has(#rl-intro-overlay:not(:has(#rl-intro-skip-toggle:checked))){--rl-id:2.9s}'
            '@media (max-width:768px){:root{--rl-bc:none}}'
        )

    return f"""
    <style>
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
            font-size: 12px !important;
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
            font-size: 12px !important;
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
            font-size: 12px !important;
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
            font-size: 12px !important;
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
            font-size: 12px;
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
            font-size: 12px !important;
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
            font-size: 12px !important;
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
           SIDEBAR: FLAT 260px --bg-2, 1px RIGHT BORDER, 36px LEFT-ALIGNED ITEMS
           ==================================================== */
        div[data-testid="stSidebarNav"],
        ul[data-testid="stSidebarNavItems"],
        div[data-testid="stSidebarNavSeparator"],
        [data-testid="stSidebarNav"] *,
        nav[data-testid="stSidebarNav"] {{
            display: none !important;
        }}

        /* Unauthenticated auth-gate hides sidebar via marker (single CSS source in theme.py) */
        .stApp:has(.rl-auth-gate-marker) [data-testid="stSidebar"],
        .stApp:has(.rl-auth-gate-marker) section[data-testid="stSidebar"],
        .stApp:has(.rl-auth-gate-marker) [data-testid="collapsedControl"],
        .stApp:has(.rl-auth-gate-marker) div[data-testid="stSidebarCollapsedControl"],
        .stApp:has(.rl-auth-gate-marker) [data-testid="stSidebarCollapseButton"] {{
            display: none !important;
        }}
        .stApp:has(.rl-auth-gate-marker) .main .block-container {{
            max-width: 1320px !important;
            padding-top: 1.8rem !important;
            padding-bottom: 3rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
        }}

        section[data-testid="stSidebar"],
        [data-testid="stSidebar"] {{
            background-color: var(--bg-2) !important;
            background: var(--bg-2) !important;
            background-image: none !important;
            border-right: 1px solid var(--border) !important;
            box-shadow: none !important;
            backdrop-filter: none !important;
            -webkit-backdrop-filter: none !important;
            transition: opacity 0.2s ease !important;
            transform: none !important;
        }}
        section[data-testid="stSidebar"][data-collapsed="false"],
        [data-testid="stSidebar"][data-collapsed="false"] {{
            width: 260px !important;
            min-width: 260px !important;
            max-width: 260px !important;
            opacity: 1 !important;
            visibility: visible !important;
            pointer-events: auto !important;
        }}
        section[data-testid="stSidebar"][data-collapsed="true"],
        [data-testid="stSidebar"][data-collapsed="true"],
        section[data-testid="stSidebar"][aria-expanded="false"],
        [data-testid="stSidebar"][aria-expanded="false"] {{
            width: 0px !important;
            min-width: 0px !important;
            max-width: 0px !important;
            padding: 0 !important;
            margin: 0 !important;
            opacity: 0 !important;
            visibility: hidden !important;
            overflow: hidden !important;
            border-right: none !important;
            pointer-events: none !important;
            transform: none !important;
        }}

        section[data-testid="stSidebar"] .block-container,
        section[data-testid="stSidebar"] > div:first-child {{
            padding: 1rem 0.75rem 1.25rem 0.75rem !important;
            background: transparent !important;
            background-image: none !important;
        }}

        /* Ensure collapse / reopen controls stay visible & opacity-only */
        [data-testid="collapsedControl"],
        div[data-testid="stSidebarCollapsedControl"],
        [data-testid="stSidebarCollapseButton"] {{
            transition: opacity 0.18s ease !important;
            transform: none !important;
        }}

        /* Sidebar Top Brand */
        .rl-sb-brand {{
            display: flex;
            align-items: center;
            gap: 0.6rem;
            padding: 0.25rem 0.4rem 0.85rem 0.4rem;
            margin-bottom: 0.6rem;
            border-bottom: 1px solid var(--border);
        }}
        .rl-sb-logo {{
            width: 28px;
            height: 28px;
            flex-shrink: 0;
            display: inline-flex;
            align-items: center;
            justify-content: center;
        }}
        .rl-sb-title {{
            font-size: 15px;
            font-weight: 700;
            color: var(--text);
            line-height: 1.15;
            letter-spacing: -0.02em;
        }}
        .rl-sb-sub {{
            font-size: 12px;
            font-weight: 500;
            color: var(--faint);
            line-height: 1.2;
        }}

        /* Sidebar Section Labels: small uppercase 12px in --faint */
        .sidebar-section-label {{
            font-size: 12px !important;
            font-weight: 700 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.08em !important;
            color: var(--faint) !important;
            margin: 0.85rem 0 0.25rem 0.45rem !important;
        }}

        /* Sidebar Collapsible Sections (SHOP, RESEARCH) styled flat */
        section[data-testid="stSidebar"] div[data-testid="stExpander"] {{
            background: transparent !important;
            border: none !important;
            border-radius: 8px !important;
            padding: 0 !important;
            margin: 0.35rem 0 0.15rem 0 !important;
            box-shadow: none !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stExpander"] details {{
            background: transparent !important;
            border: none !important;
            padding: 0 !important;
            margin: 0 !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stExpander"] details summary {{
            font-size: 12px !important;
            font-weight: 700 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.08em !important;
            color: var(--faint) !important;
            padding: 0.35rem 0.45rem !important;
            border-radius: 6px !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stExpander"] details summary:hover {{
            background: var(--panel) !important;
            color: var(--muted) !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stExpander"] div[data-testid="stExpanderDetails"] {{
            padding: 0.15rem 0 0.25rem 0 !important;
        }}

        /* Radio Navigation and Sidebar Buttons: Left-aligned, 36px height, 14px, muted */
        div[data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child {{
            display: none !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label {{
            background: transparent !important;
            border: none !important;
            border-left: 2px solid transparent !important;
            border-radius: 8px !important;
            padding: 0 0.75rem !important;
            margin-bottom: 2px !important;
            color: var(--muted) !important;
            font-weight: 500 !important;
            font-size: 14px !important;
            transition: background 0.15s ease, color 0.15s ease !important;
            cursor: pointer !important;
            display: flex !important;
            align-items: center !important;
            justify-content: flex-start !important;
            text-align: left !important;
            min-height: 36px !important;
            height: 36px !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label:hover {{
            background: var(--panel) !important;
            color: var(--text) !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label[data-checked="true"],
        div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {{
            background: var(--panel-2) !important;
            border: none !important;
            border-left: 2px solid var(--accent) !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}

        /* Sidebar nav buttons */
        section[data-testid="stSidebar"] div[data-testid="stButton"] button {{
            min-height: 36px !important;
            height: 36px !important;
            padding: 0 0.65rem !important;
            font-size: 14px !important;
            border-radius: 0 8px 8px 0 !important;
            box-shadow: none !important;
            text-align: left !important;
            justify-content: flex-start !important;
            width: 100% !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button > div,
        section[data-testid="stSidebar"] div[data-testid="stButton"] button [data-testid="stMarkdownContainer"],
        section[data-testid="stSidebar"] div[data-testid="stButton"] button * {{
            text-align: left !important;
            justify-content: flex-start !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button > div {{
            width: 100% !important;
            display: flex !important;
            align-items: center !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button p {{
            font-size: 14px !important;
            font-weight: inherit !important;
            text-align: left !important;
            margin: 0 auto 0 0 !important;
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
            width: 100% !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button[kind="primary"] {{
            background: var(--panel-2) !important;
            border: none !important;
            border-left: 2px solid var(--accent) !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
            box-shadow: none !important;
            min-height: 36px !important;
            height: 36px !important;
            text-align: left !important;
            justify-content: flex-start !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button:not([kind="primary"]) {{
            background: transparent !important;
            border: none !important;
            border-left: 2px solid transparent !important;
            color: var(--muted) !important;
            font-weight: 400 !important;
            box-shadow: none !important;
            text-align: left !important;
            justify-content: flex-start !important;
            min-height: 36px !important;
            height: 36px !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button:not([kind="primary"]):hover {{
            background: var(--panel) !important;
            border: none !important;
            border-left: 2px solid transparent !important;
            color: var(--text) !important;
        }}
        /* Sidebar Install Card container styling */
        section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"]:has(> div .rl-sb-install-card) {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 0.55rem 0.65rem 0.4rem 0.65rem !important;
            margin-top: 0.45rem !important;
        }}
        .rl-sb-install-card {{
            background: transparent;
            border: none;
            padding: 0 0 0.25rem 0;
            margin: 0;
        }}

        /* Bottom Compact User Card & Install App Card */
        .rl-sb-user-card {{
            background: var(--panel);
            border: 1px solid var(--border);
            border-radius: var(--radius);
            padding: 0.6rem 0.75rem;
            display: flex;
            align-items: center;
            gap: 0.6rem;
            margin-top: 0.5rem;
            margin-bottom: 0.25rem;
        }}
        .rl-sb-avatar {{
            width: 30px;
            height: 30px;
            border-radius: 50%;
            background: var(--panel-2);
            border: 1px solid var(--border-strong);
            color: var(--text);
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 0.82rem;
            flex-shrink: 0;
        }}
        .rl-sb-user-name {{
            font-weight: 600;
            font-size: 13px;
            color: var(--text);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            line-height: 1.25;
        }}
        .rl-sb-user-role {{
            font-size: 12px;
            color: var(--faint);
            font-weight: 500;
            line-height: 1.2;
        }}
        .rl-sb-text-btn-wrap div[data-testid="stButton"] button {{
            height: 28px !important;
            min-height: 28px !important;
            padding: 0 0.45rem !important;
            font-size: 12px !important;
            color: var(--faint) !important;
            background: transparent !important;
            border: none !important;
            justify-content: flex-start !important;
        }}
        .rl-sb-text-btn-wrap div[data-testid="stButton"] button:hover {{
            color: var(--text) !important;
            background: transparent !important;
        }}
        .rl-sb-install-title {{
            font-size: 12px;
            font-weight: 600;
            color: var(--text);
            margin-bottom: 0.15rem;
        }}
        .rl-sb-install-sub {{
            font-size: 12px;
            color: var(--faint);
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
            background: var(--accent-2) !important;
            border: 1px solid var(--accent-2) !important;
            color: #FFFFFF !important;
        }}
        div[data-testid="stButton"] button[kind="primary"]:hover {{
            background: var(--accent-2) !important;
            border-color: var(--accent) !important;
            filter: brightness(1.08);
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
        div[data-testid="stCode"] pre,
        div[data-testid="stCode"] pre code {{
            white-space: pre-wrap !important;
            word-break: break-all !important;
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
            color: var(--text) !important;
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
            color: var(--text) !important;
            font-variant-numeric: tabular-nums !important;
        }}
        div[data-testid="stMetricLabel"] {{
            color: var(--muted) !important;
            text-transform: uppercase !important;
            font-size: 12px !important;
            letter-spacing: 0.08em !important;
        }}
        /* Plotly Containers (Transparent Background) */
        div[data-testid="stPlotlyChart"],
        .js-plotly-plot,
        .plot-container,
        .plotly {{
            background: transparent !important;
            background-color: transparent !important;
        }}

        /* ====================================================
           BACKGROUND DEPTH: 3 BLURRED GLOW ORBS
           ==================================================== */
        .rl-bg-orb-container {{
            position: fixed;
            top: 0;
            left: 0;
            width: 100vw;
            height: 100vh;
            pointer-events: none;
            z-index: 0;
            overflow: hidden;
        }}
        .rl-bg-orb {{
            position: absolute;
            border-radius: 50%;
            filter: blur(100px);
            -webkit-filter: blur(100px);
            pointer-events: none;
            opacity: 0.22;
        }}
        .rl-orb-purple {{
            top: -80px;
            left: -80px;
            width: 580px;
            height: 580px;
            background: radial-gradient(circle, var(--accent) 0%, rgba(155, 92, 255, 0) 70%);
            animation: rl-drift-1 26s ease-in-out infinite alternate;
        }}
        .rl-orb-cyan {{
            top: 35%;
            right: -80px;
            width: 520px;
            height: 520px;
            background: radial-gradient(circle, var(--cyan) 0%, rgba(34, 211, 238, 0) 70%);
            animation: rl-drift-2 28s ease-in-out infinite alternate;
        }}
        .rl-orb-magenta {{
            bottom: -120px;
            left: 20%;
            width: 600px;
            height: 600px;
            background: radial-gradient(circle, rgba(236, 72, 153, 0.9) 0%, rgba(236, 72, 153, 0) 70%);
            animation: rl-drift-3 24s ease-in-out infinite alternate;
        }}
        @keyframes rl-drift-1 {{
            0% {{ transform: translate(0, 0) scale(1); }}
            100% {{ transform: translate(70px, 50px) scale(1.1); }}
        }}
        @keyframes rl-drift-2 {{
            0% {{ transform: translate(0, 0) scale(1); }}
            100% {{ transform: translate(-60px, -40px) scale(0.95); }}
        }}
        @keyframes rl-drift-3 {{
            0% {{ transform: translate(0, 0) scale(1); }}
            100% {{ transform: translate(50px, -60px) scale(1.06); }}
        }}

        /* ====================================================
           SLIM 64px STICKY TOP BAR
           ==================================================== */
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) {{
            position: sticky !important;
            top: 0 !important;
            z-index: 999 !important;
            background: rgba(14, 11, 31, 0.7) !important;
            backdrop-filter: blur(12px) !important;
            -webkit-backdrop-filter: blur(12px) !important;
            border-bottom: 1px solid var(--border) !important;
            border-radius: 12px !important;
            height: 64px !important;
            min-height: 64px !important;
            max-height: 64px !important;
            display: flex !important;
            flex-direction: row !important;
            align-items: center !important;
            justify-content: space-between !important;
            width: 100% !important;
            padding: 0 1rem !important;
            margin-bottom: 1.5rem !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="stHorizontalBlock"],
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) [data-testid="stHorizontalBlock"] {{
            display: flex !important;
            flex-direction: row !important;
            align-items: center !important;
            justify-content: flex-end !important;
            flex-wrap: nowrap !important;
            gap: 0.5rem !important;
            width: auto !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="column"],
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="stColumn"] {{
            width: auto !important;
            min-width: 0 !important;
            display: flex !important;
            align-items: center !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="column"]:first-child,
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="stColumn"]:first-child {{
            display: flex !important;
            align-items: center !important;
            justify-content: flex-start !important;
            flex: 1 1 auto !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="column"]:last-child,
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="stColumn"]:last-child {{
            display: flex !important;
            align-items: center !important;
            justify-content: flex-end !important;
            flex: 0 0 auto !important;
            margin-left: auto !important;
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
            color: var(--text);
            box-shadow: 0 0 14px rgba(155, 92, 255, 0.4);
        }}
        .rl-brand-name {{
            font-size: 1.25rem;
            font-weight: 800;
            color: var(--text);
            letter-spacing: -0.02em;
        }}
        .rl-brand-name span {{
            color: var(--accent);
        }}

        .rl-auth-heading {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
            font-size: 1.4rem !important;
            font-weight: 700 !important;
            color: var(--text) !important;
            margin: 0 0 0.35rem 0 !important;
            letter-spacing: -0.02em !important;
            text-align: center !important;
            width: 100% !important;
            display: block !important;
        }}

        /* Suppress Streamlit's header hover-action elements inside auth cards and centered headings */
        div[data-testid="stHeadingWithActionElements"] span[data-testid="stHeaderActionElements"],
        div:has(> .rl-star-logo) span[data-testid="stHeaderActionElements"],
        h2 span[data-testid="stHeaderActionElements"],
        h3 span[data-testid="stHeaderActionElements"] {{
            display: none !important;
            width: 0 !important;
            height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
        }}

        /* Top Bar text links: "Log in" and "Create account" (14px, muted, hover = white) */
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) button[kind="secondary"],
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) button:not([kind="primary"]) {{
            background: transparent !important;
            border: none !important;
            color: var(--muted) !important;
            font-size: 14px !important;
            font-weight: 500 !important;
            height: 36px !important;
            min-height: 36px !important;
            box-shadow: none !important;
            padding: 0 0.5rem !important;
            transition: color 0.15s ease !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) button[kind="secondary"]:hover,
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) button:not([kind="primary"]):hover {{
            color: var(--text) !important;
            background: transparent !important;
        }}

        /* ONE accent pill button "Download app" (filled accent-2 for WCAG AA contrast) */
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) button[kind="primary"] {{
            background: var(--accent-2) !important;
            border: 1px solid var(--accent-2) !important;
            border-radius: 9999px !important;
            color: #FFFFFF !important;
            font-size: 13.5px !important;
            font-weight: 600 !important;
            height: 36px !important;
            min-height: 36px !important;
            padding: 0 1.15rem !important;
            box-shadow: 0 2px 12px rgba(155, 92, 255, 0.4) !important;
            transition: all 0.15s ease !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) button[kind="primary"]:hover {{
            background: var(--accent-2) !important;
            border-color: var(--accent-2) !important;
            transform: translateY(-1px) !important;
            box-shadow: 0 4px 16px rgba(155, 92, 255, 0.5) !important;
        }}

        /* Top Bar HTML static fallback container */
        .rl-top-bar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.6rem 0.4rem;
            margin-bottom: 1.25rem;
            border-bottom: 1px solid var(--border);
            min-height: 48px;
        }}
        .rl-top-bar-actions {{
            display: flex;
            align-items: center;
            gap: 0.85rem;
        }}
        .rl-tb-btn-accent {{
            background: var(--accent) !important;
            border: none !important;
            border-radius: 9999px !important;
            color: var(--text) !important;
            font-size: 13.5px !important;
            font-weight: 600 !important;
            height: 36px !important;
            padding: 0 1.15rem !important;
            cursor: pointer;
            box-shadow: 0 2px 12px rgba(155, 92, 255, 0.4);
        }}

        /* ====================================================
           HERO & LANDING TYPOGRAPHY & STAT BLOCKS
           ==================================================== */
        .rl-hero-headline {{
            font-size: 58px !important;
            font-weight: 700 !important;
            color: var(--text) !important;
            line-height: 1.12 !important;
            letter-spacing: -0.035em !important;
            margin: 0 0 1rem 0 !important;
        }}
        .rl-hero-gradient-text {{
            background: linear-gradient(135deg, var(--accent) 0%, var(--cyan) 100%) !important;
            -webkit-background-clip: text !important;
            -webkit-text-fill-color: transparent !important;
            display: inline-block !important;
        }}
        .rl-hero-subtitle {{
            font-size: 18px !important;
            color: var(--muted) !important;
            line-height: 1.6 !important;
            max-width: 560px !important;
            margin: 0 0 1.5rem 0 !important;
        }}
        .rl-stat-blocks-row {{
            display: flex;
            gap: 2rem;
            flex-wrap: wrap;
            margin-bottom: 1.75rem;
        }}
        .rl-stat-block {{
            display: flex;
            flex-direction: column;
        }}
        .rl-stat-num {{
            font-size: 28px !important;
            font-weight: 700 !important;
            color: var(--text) !important;
            font-variant-numeric: tabular-nums !important;
            letter-spacing: -0.02em !important;
            line-height: 1.15 !important;
        }}
        .rl-stat-lbl {{
            font-size: 12px !important;
            color: var(--muted) !important;
            text-transform: uppercase !important;
            letter-spacing: 0.06em !important;
            font-weight: 500 !important;
            margin-top: 0.25rem !important;
        }}
        .rl-ghost-btn {{
            display: flex;
            align-items: center;
            justify-content: center;
            height: 40px;
            border-radius: var(--radius);
            border: 1px solid var(--border);
            color: var(--text) !important;
            text-decoration: none !important;
            font-size: 14px;
            font-weight: 600;
            transition: all 0.15s ease;
            padding: 0 1.1rem;
        }}
        .rl-ghost-btn:hover {{
            background: var(--panel-2) !important;
            border-color: var(--border-hover) !important;
        }}

        /* ====================================================
           LOGIN CARD: SOFT PURPLE GLOW & GRADIENT BORDER
           ==================================================== */
        .rl-landing-content {{
            min-height: 340px;
        }}
        .rl-auth-card,
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.rl-auth-card-marker) {{
            background: var(--panel) !important;
            border: 1px solid transparent !important;
            background-image: linear-gradient(var(--panel), var(--panel)), linear-gradient(135deg, rgba(155, 92, 255, 0.55) 0%, rgba(34, 211, 238, 0.3) 100%) !important;
            background-origin: border-box !important;
            background-clip: padding-box, border-box !important;
            border-radius: var(--radius) !important;
            box-shadow: 0 0 80px rgba(155, 92, 255, 0.25), 0 16px 40px -8px rgba(0, 0, 0, 0.45) !important;
            padding: 2.2rem 1.8rem !important;
            max-width: 420px !important;
            width: 100% !important;
            min-height: 560px !important;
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

        /* Login Card Elements */
        .rl-divider {{
            display: flex;
            align-items: center;
            text-align: center;
            margin: 1.1rem 0;
            color: var(--faint);
            font-size: 12px;
            text-transform: lowercase;
        }}
        .rl-divider::before, .rl-divider::after {{
            content: '';
            flex: 1;
            border-bottom: 1px solid var(--border);
        }}
        .rl-divider span {{
            padding: 0 0.75rem;
        }}

        /* Forgot password text button under password field */
        div:has(> button[key="btn_toggle_forgot"]) button,
        button[key="btn_toggle_forgot"] {{
            background: transparent !important;
            border: none !important;
            color: var(--muted) !important;
            font-size: 12px !important;
            padding: 0 !important;
            min-height: 24px !important;
            height: 24px !important;
            text-align: right !important;
            justify-content: flex-end !important;
        }}
        div:has(> button[key="btn_toggle_forgot"]) button:hover,
        button[key="btn_toggle_forgot"]:hover {{
            color: var(--text) !important;
            background: transparent !important;
        }}

        /* Ghost buttons for Google & Guest in login card */
        div:has(> button[key="btn_login_google"]) button,
        div:has(> button[key="btn_auth_guest_preview"]) button {{
            background: transparent !important;
            border: 1px solid var(--border) !important;
            color: var(--text) !important;
            height: 40px !important;
            min-height: 40px !important;
        }}
        div:has(> button[key="btn_login_google"]) button:hover,
        div:has(> button[key="btn_auth_guest_preview"]) button:hover {{
            background: var(--panel-2) !important;
            border-color: var(--border-hover) !important;
        }}

        /* Phone SMS link */
        div:has(> button[key="btn_switch_phone"]) button {{
            background: transparent !important;
            border: none !important;
            color: var(--muted) !important;
            font-size: 12.5px !important;
            padding: 0 !important;
            min-height: 28px !important;
            height: 28px !important;
            margin: 0.25rem auto 0 auto !important;
        }}
        div:has(> button[key="btn_switch_phone"]) button:hover {{
            color: var(--text) !important;
            background: transparent !important;
        }}

        /* Create account text link at bottom */
        .rl-signup-prompt {{
            text-align: center;
            font-size: 13px;
            color: var(--muted);
            margin: 1.1rem 0 0.2rem 0;
        }}
        div:has(> button[key="btn_goto_signup"]) button {{
            background: transparent !important;
            border: none !important;
            color: var(--accent) !important;
            font-size: 13.5px !important;
            font-weight: 600 !important;
            padding: 0 !important;
            min-height: 28px !important;
            height: 28px !important;
            margin: 0 auto !important;
        }}
        div:has(> button[key="btn_goto_signup"]) button:hover {{
            color: var(--text) !important;
            background: transparent !important;
            text-decoration: underline !important;
        }}

        /* ====================================================
           PRODUCT PREVIEW: WIDE CARD & ANIMATIONS
           ==================================================== */
        .rl-preview-wide {{
            background: var(--panel) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: var(--radius) !important;
            padding: 1.8rem 2rem !important;
            box-shadow: 0 20px 60px -15px rgba(155, 92, 255, 0.22), 0 0 0 1px rgba(255, 255, 255, 0.05) !important;
            margin: 2rem 0 !important;
            position: relative;
        }}
        .rl-float-chip {{
            animation: rl-float 6s ease-in-out infinite;
        }}
        .rl-float-delay-1 {{ animation-delay: 0s; }}
        .rl-float-delay-2 {{ animation-delay: 2s; }}
        .rl-float-delay-3 {{ animation-delay: 4s; }}

        @keyframes rl-float {{
            0%, 100% {{ transform: translateY(0); }}
            50% {{ transform: translateY(-6px); }}
        }}

        @keyframes rl-bar-fill {{
            from {{ width: 0%; }}
            to {{ width: 72%; }}
        }}
        .rl-bar-animated-pos {{
            animation: rl-bar-fill 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        }}

        .rl-word-pos {{
            color: var(--pos) !important;
            background: rgba(52, 211, 153, 0.15) !important;
            padding: 2px 6px !important;
            border-radius: 4px !important;
            font-weight: 600 !important;
        }}
        .rl-word-neg {{
            color: var(--neg) !important;
            background: rgba(248, 113, 113, 0.15) !important;
            padding: 2px 6px !important;
            border-radius: 4px !important;
            font-weight: 600 !important;
        }}
        .rl-word-neg-wavy {{
            color: var(--neg) !important;
            text-decoration: underline wavy var(--neg) !important;
            font-weight: 600 !important;
        }}

        /* Score Ring with CSS conic-gradient */
        .rl-gauge-ring {{
            width: 80px;
            height: 80px;
            border-radius: 50%;
            background: conic-gradient(var(--pos) 0deg 345deg, rgba(255, 255, 255, 0.08) 345deg 360deg);
            display: flex;
            align-items: center;
            justify-content: center;
            position: relative;
        }}
        .rl-gauge-inner {{
            width: 62px;
            height: 62px;
            border-radius: 50%;
            background: var(--panel-2);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
        }}
        .rl-gauge-val {{
            font-size: 16px;
            font-weight: 800;
            color: var(--pos);
            font-variant-numeric: tabular-nums;
            line-height: 1;
        }}
        .rl-gauge-lbl {{
            font-size: 8.5px;
            color: var(--muted);
            text-transform: uppercase;
            font-weight: 600;
            margin-top: 2px;
        }}

        /* ====================================================
           SECTIONS BELOW: HOW IT WORKS, BENTO, MARQUEE, CTA
           ==================================================== */
        .rl-how-it-works-row {{
            position: relative;
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 1.25rem;
            margin-top: 1.25rem;
        }}
        .rl-how-it-works-row::before {{
            content: '';
            position: absolute;
            top: 48px;
            left: 12%;
            right: 12%;
            height: 1px;
            border-top: 1px dashed var(--border-strong);
            z-index: 0;
            pointer-events: none;
        }}
        .rl-step-card {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 1.4rem !important;
            position: relative;
            z-index: 1;
        }}
        .rl-step-num {{
            font-size: 32px !important;
            font-weight: 800 !important;
            color: var(--faint) !important;
            opacity: 0.45 !important;
            line-height: 1 !important;
            margin-bottom: 0.5rem !important;
            font-variant-numeric: tabular-nums !important;
        }}

        /* Bento Grid */
        .rl-bento-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 1rem;
            margin-top: 1.25rem;
        }}
        .rl-bento-card {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 1.3rem !important;
            transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease !important;
        }}
        .rl-bento-card:hover {{
            transform: translateY(-4px) !important;
            border-color: rgba(155, 92, 255, 0.55) !important;
            box-shadow: 0 12px 30px rgba(155, 92, 255, 0.22) !important;
        }}
        .rl-bento-span-2 {{
            grid-column: span 2;
        }}

        /* Built with Marquee */
        .rl-marquee-wrapper {{
            overflow: hidden;
            white-space: nowrap;
            position: relative;
            padding: 0.5rem 0;
            mask-image: linear-gradient(to right, transparent, black 10%, black 90%, transparent);
            -webkit-mask-image: linear-gradient(to right, transparent, black 10%, black 90%, transparent);
        }}
        .rl-marquee-inner {{
            display: inline-flex;
            gap: 0.85rem;
            animation: rl-marquee 24s linear infinite;
        }}
        .rl-marquee-wrapper:hover .rl-marquee-inner {{
            animation-play-state: paused;
        }}
        @keyframes rl-marquee {{
            0% {{ transform: translateX(0); }}
            100% {{ transform: translateX(-50%); }}
        }}

        /* CTA Band */
        .rl-cta-band {{
            background: linear-gradient(135deg, rgba(155, 92, 255, 0.18) 0%, rgba(34, 211, 238, 0.08) 100%) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: var(--radius) !important;
            padding: 2.5rem 2rem !important;
            text-align: center;
            margin: 3rem 0 1.5rem 0 !important;
            box-shadow: 0 16px 40px -10px rgba(155, 92, 255, 0.2) !important;
        }}

        /* Scroll reveal staggered */
        @keyframes rl-fade-in-up {{
            from {{ opacity: 0; transform: translateY(12px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        .rl-reveal {{
            animation: rl-fade-in-up 0.4s ease forwards;
        }}
        .rl-delay-1 {{ animation-delay: 80ms; }}
        .rl-delay-2 {{ animation-delay: 160ms; }}
        .rl-delay-3 {{ animation-delay: 240ms; }}
        .rl-delay-4 {{ animation-delay: 320ms; }}

        /* ====================================================
           SIGNED-IN FLAT SAAS DASHBOARD SHELL
           ==================================================== */
        .stApp:has(.rl-saas-shell-marker),
        .stApp:has(.rl-saas-shell-marker) div[data-testid="stAppViewContainer"],
        .stApp:has(.rl-saas-shell-marker) section[data-testid="stMain"],
        .stApp:has(.rl-saas-shell-marker) div[data-testid="stMain"],
        .stApp:has(.rl-saas-shell-marker) .main .block-container {{
            background-color: var(--bg) !important;
            background-image: {"none !important" if reduce_effects else "radial-gradient(900px 420px at 50% -10%, rgba(155, 92, 255, 0.10), transparent 70%) !important"};
            background-size: 100% 100% !important;
            background-attachment: scroll !important;
            font-size: 14px !important;
        }}
        .stApp:has(.rl-saas-shell-marker) header[data-testid="stHeader"] {{
            height: 2.5rem !important;
            min-height: 2.5rem !important;
        }}
        .stApp:has(.rl-saas-shell-marker) div[data-testid="stMainBlockContainer"],
        .stApp:has(.rl-saas-shell-marker) .main .block-container {{
            padding: 0.5rem 2rem 2.5rem 2rem !important;
            max-width: 1320px !important;
        }}
        .stApp:has(.rl-saas-shell-marker) .rl-bg-orb-container {{
            display: none !important;
        }}
        .stApp:has(.rl-saas-shell-marker) .rl-glass,
        .stApp:has(.rl-saas-shell-marker) .rl-glass-strong,
        .stApp:has(.rl-saas-shell-marker) .metric-card,
        .stApp:has(.rl-saas-shell-marker) .topic-card,
        .stApp:has(.rl-saas-shell-marker) .aspect-card,
        .stApp:has(.rl-saas-shell-marker) .layer-card,
        .stApp:has(.rl-saas-shell-marker) .spec-box,
        .stApp:has(.rl-saas-shell-marker) .hero-banner {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 20px 24px !important;
            box-shadow: none !important;
        }}
        .stApp:has(.rl-saas-shell-marker) .rl-glass:hover,
        .stApp:has(.rl-saas-shell-marker) .metric-card:hover,
        .stApp:has(.rl-saas-shell-marker) .topic-card:hover,
        .stApp:has(.rl-saas-shell-marker) .aspect-card:hover {{
            background: var(--panel-2) !important;
            border-color: var(--border-strong) !important;
        }}
        .stApp:has(.rl-saas-shell-marker) div[data-testid="stVerticalBlock"] {{
            gap: 1.1rem !important;
        }}
        .stApp:has(.rl-saas-shell-marker) div[data-testid="stHorizontalBlock"] {{
            gap: 1.1rem !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {{
            gap: 0.25rem !important;
        }}

        /* Dashboard Slim SaaS Top Bar */
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) {{
            position: sticky !important;
            top: 0 !important;
            z-index: 999 !important;
            background: var(--bg) !important;
            border-bottom: 1px solid var(--border) !important;
            border-radius: 0 !important;
            height: 56px !important;
            min-height: 56px !important;
            max-height: 56px !important;
            display: flex !important;
            flex-direction: row !important;
            align-items: center !important;
            justify-content: space-between !important;
            gap: 10px !important;
            padding: 0 !important;
            margin-bottom: 1.25rem !important;
            width: 100% !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="column"],
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stColumn"] {{
            display: flex !important;
            align-items: center !important;
            min-width: 0 !important;
            margin-bottom: 0 !important;
        }}
        @media (min-width: 769px) {{
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-crumb) {{
                flex: 1 1 auto !important;
                width: auto !important;
                max-width: none !important;
                justify-content: flex-start !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-search-desktop) {{
                flex: 0 1 260px !important;
                width: 260px !important;
                max-width: 260px !important;
                min-width: 160px !important;
                margin-left: auto !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-search-desktop) div[data-testid="stTextInput"] {{
                width: 100% !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-tray-pill),
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-dl-auth) {{
                flex: 0 0 auto !important;
                width: auto !important;
                max-width: none !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-avatar-btn) {{
                flex: 0 0 36px !important;
                width: 36px !important;
                min-width: 36px !important;
                max-width: 36px !important;
                justify-content: flex-end !important;
                margin-left: 0 !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-avatar-btn) div[data-testid="stButton"] button {{
                width: 36px !important;
                min-width: 36px !important;
                max-width: 36px !important;
                height: 36px !important;
                min-height: 36px !important;
                padding: 0 !important;
                border-radius: 9999px !important;
            }}
        }}
        div[data-testid="stDialog"] [role="dialog"] {{
            background: var(--panel) !important;
            border: 1px solid var(--border-strong) !important;
            color: var(--text) !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stTextInput"] {{
            margin: 0 !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stTextInput"] input {{
            height: 34px !important;
            min-height: 34px !important;
            font-size: 13px !important;
            padding: 0 0.75rem !important;
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: 8px !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="column"]:has(.rl-tb-crumb),
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stColumn"]:has(.rl-tb-crumb) {{
            min-height: 28px !important;
            height: auto !important;
            overflow: visible !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stColumn"]:has(.rl-tb-crumb) :is([data-testid="stMarkdown"],[data-testid="stMarkdown"] > div,[data-testid="stMarkdownContainer"]) {{
            margin-bottom: 0 !important;
            min-height: 24px !important;
            height: auto !important;
            overflow: visible !important;
            display: flex !important;
            align-items: center !important;
            width: 100% !important;
        }}
        .rl-tb-crumb {{
            display: flex;
            align-items: center;
            gap: 0.35rem;
            font-size: 13px;
            line-height: 1.35;
            min-height: 22px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            width: 100%;
        }}
        .rl-tb-crumb-prefix {{
            color: var(--faint);
            font-weight: 500;
        }}
        .rl-tb-crumb-page {{
            color: var(--text);
            font-weight: 600;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .rl-tb-tray-pill {{
            background: var(--panel);
            border: 1px solid var(--border);
            color: var(--text);
            border-radius: 9999px;
            height: 32px;
            padding: 0 0.7rem;
            font-size: 12px;
            font-weight: 600;
            font-variant-numeric: tabular-nums;
            display: inline-flex;
            align-items: center;
            gap: 0.3rem;
            white-space: nowrap;
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-avatar-btn) div[data-testid="stButton"] button,
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-search-icon-btn) div[data-testid="stButton"] button {{
            height: 32px !important;
            min-height: 32px !important;
            padding: 0 0.55rem !important;
            border-radius: 9999px !important;
            background: var(--panel-2) !important;
            border: 1px solid var(--border-strong) !important;
            color: var(--text) !important;
            font-size: 12px !important;
            font-weight: 700 !important;
        }}
        .rl-tb-search-mobile {{
            display: none !important;
        }}
        @media (min-width: 769px) {{
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="column"]:has(.rl-tb-search-mobile),
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stColumn"]:has(.rl-tb-search-mobile) {{
                display: none !important;
            }}
        }}
        div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) button[kind="primary"] {{
            background: var(--accent-2) !important;
            border: 1px solid var(--accent-2) !important;
            border-radius: 8px !important;
            color: #FFFFFF !important;
            font-size: 12.5px !important;
            font-weight: 600 !important;
            height: 36px !important;
            min-height: 36px !important;
            padding: 0 0.75rem !important;
            box-shadow: none !important;
            white-space: nowrap !important;
        }}

        /* Page Header Pattern (Section Kicker -> 28px Title -> 1-line Muted Description) */
        .rl-page-header {{
            margin: 0 0 1.25rem 0;
            padding-bottom: 0.9rem;
            border-bottom: 1px solid var(--border);
        }}
        .rl-page-kicker {{
            font-size: 12px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--faint);
            margin-bottom: 0.25rem;
        }}
        .rl-page-title {{
            font-size: 28px !important;
            font-weight: 700 !important;
            letter-spacing: -0.025em !important;
            color: var(--text) !important;
            margin: 0 0 0.25rem 0 !important;
            line-height: 1.2 !important;
        }}
        .rl-page-desc {{
            font-size: 14px;
            color: var(--muted);
            margin: 0;
            line-height: 1.45;
        }}

        /* Flat Product Card & Dismissible Home Banner */
        .rl-home-banner {{
            background: var(--panel);
            border: 1px solid var(--border);
            border-left: 2px solid var(--accent);
            border-radius: var(--radius);
            padding: 16px 20px;
            margin-bottom: 0.5rem;
        }}
        .rl-home-banner-title {{
            font-size: 14px;
            font-weight: 600;
            color: var(--text);
            margin-bottom: 0.15rem;
        }}
        .rl-home-banner-sub {{
            font-size: 13px;
            color: var(--muted);
        }}
        .rl-product-card {{
            background: var(--panel);
            border: 1px solid var(--border);
            border-radius: var(--radius);
            padding: 20px;
            margin-bottom: 0.85rem;
        }}
        .rl-ext-link {{
            font-size: 0.78rem;
            color: var(--mixed) !important;
            font-weight: 600;
            text-decoration: none;
        }}
        .rl-num-tabular {{
            font-variant-numeric: tabular-nums;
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
            section[data-testid="stSidebar"][data-collapsed="false"],
            [data-testid="stSidebar"][data-collapsed="false"] {{
                position: fixed !important;
                top: 0 !important;
                left: 0 !important;
                bottom: 0 !important;
                width: 260px !important;
                min-width: 260px !important;
                max-width: 82vw !important;
                z-index: 99999 !important;
                opacity: 1 !important;
                visibility: visible !important;
                pointer-events: auto !important;
            }}
            section[data-testid="stSidebar"][data-collapsed="true"],
            [data-testid="stSidebar"][data-collapsed="true"],
            section[data-testid="stSidebar"][aria-expanded="false"],
            [data-testid="stSidebar"][aria-expanded="false"] {{
                width: 0px !important;
                min-width: 0px !important;
                max-width: 0px !important;
                opacity: 0 !important;
                visibility: hidden !important;
                overflow: hidden !important;
                pointer-events: none !important;
            }}
            section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] {{
                display: flex !important;
                flex-direction: row !important;
                flex-wrap: nowrap !important;
                align-items: center !important;
            }}
            div[data-testid="stMain"] div[data-testid="stHorizontalBlock"]:not(:has(.rl-top-bar-brand)):not(:has(.rl-saas-topbar-marker)) {{
                display: flex !important;
                flex-direction: column !important;
                flex-wrap: wrap !important;
                width: 100% !important;
                min-width: 0 !important;
            }}
            /* Signed-in top bar stays ONE row on mobile: shortened breadcrumb + search icon + tray/install/avatar */
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) {{
                display: flex !important;
                flex-direction: row !important;
                align-items: center !important;
                justify-content: space-between !important;
                flex-wrap: nowrap !important;
                height: 52px !important;
                min-height: 52px !important;
                max-height: 52px !important;
                gap: 0.35rem !important;
                width: 100% !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="column"],
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stColumn"] {{
                width: auto !important;
                flex: 0 1 auto !important;
                min-width: 0 !important;
                max-width: none !important;
                margin-bottom: 0 !important;
            }}
            .rl-tb-crumb-prefix {{
                display: none !important;
            }}
            .rl-tb-search-desktop {{
                display: none !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="column"]:has(.rl-tb-search-desktop),
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stColumn"]:has(.rl-tb-search-desktop) {{
                display: none !important;
            }}
            .rl-tb-search-mobile {{
                display: inline-flex !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) .stButton > button,
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) div[data-testid="stButton"] button {{
                width: auto !important;
                min-height: 44px !important;
                min-width: 44px !important;
                padding: 0 0.6rem !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand),
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="stHorizontalBlock"],
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) [data-testid="stHorizontalBlock"] {{
                display: flex !important;
                flex-direction: row !important;
                align-items: center !important;
                justify-content: space-between !important;
                flex-wrap: nowrap !important;
                height: 56px !important;
                min-height: 56px !important;
                max-height: 56px !important;
                width: 100% !important;
                padding: 0 0.5rem !important;
                margin-bottom: 0.75rem !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="column"],
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="stColumn"] {{
                width: auto !important;
                flex: 0 1 auto !important;
                min-width: 0 !important;
                max-width: none !important;
                margin-bottom: 0 !important;
                display: flex !important;
                align-items: center !important;
            }}
            /* On mobile, hide secondary text buttons ('Log in', 'Create account') and empty spacers in top bar */
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="column"]:has(button:not([kind="primary"])),
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="stColumn"]:has(button:not([kind="primary"])),
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="column"]:not(:has(button)):not(:has(.rl-top-bar-brand)):not(:has(span)),
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) div[data-testid="stColumn"]:not(:has(button)):not(:has(.rl-top-bar-brand)):not(:has(span)) {{
                display: none !important;
            }}
            /* Download button on mobile: >=40px tap target pill aligned right */
            div[data-testid="stHorizontalBlock"]:has(.rl-top-bar-brand) button[kind="primary"] {{
                height: 40px !important;
                min-height: 40px !important;
                font-size: 12px !important;
                padding: 0 0.85rem !important;
                white-space: nowrap !important;
            }}
            div[data-testid="stMain"] div[data-testid="column"]:not(:has(.rl-top-bar-brand)):not(:has(.rl-saas-topbar-marker)),
            div[data-testid="stMain"] div[data-testid="stColumn"]:not(:has(.rl-top-bar-brand)):not(:has(.rl-saas-topbar-marker)) {{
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
            div[data-testid="stHorizontalBlock"]:has(.rl-landing-content),
            div[data-testid="stHorizontalBlock"]:has(.rl-sticky-login-marker) {{
                display: flex !important;
                flex-direction: column !important;
                gap: 0 !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-landing-content) > :nth-child(2),
            div[data-testid="column"]:has(.rl-sticky-login-marker),
            div[data-testid="stColumn"]:has(.rl-sticky-login-marker) {{
                order: -1 !important;
                min-height: 580px !important;
                margin-top: 0.75rem !important;
                margin-bottom: 2rem !important;
                position: relative !important;
                z-index: 10 !important;
                width: 100% !important;
                max-width: 100% !important;
                padding-left: 0 !important;
                padding-right: 0 !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-landing-content) > :nth-child(1),
            div[data-testid="column"]:has(.rl-landing-content),
            div[data-testid="stColumn"]:has(.rl-landing-content) {{
                order: 2 !important;
                min-height: 360px !important;
            }}
            .rl-hero-headline {{
                font-size: 36px !important;
                line-height: 1.15 !important;
            }}
            .rl-hero-subtitle {{
                font-size: 16px !important;
            }}
            .rl-stat-blocks-row {{
                gap: 1.25rem !important;
            }}
            .rl-stat-num {{
                font-size: 24px !important;
            }}
            .rl-preview-cols {{
                grid-template-columns: 1fr !important;
            }}
            .rl-how-it-works-row {{
                grid-template-columns: 1fr !important;
            }}
            .rl-how-it-works-row::before {{
                display: none !important;
            }}
            .rl-bento-grid {{
                grid-template-columns: 1fr !important;
            }}
            .rl-bento-span-2 {{
                grid-column: span 1 !important;
            }}
            .rl-kpi-value {{
                font-size: 1.55rem !important;
            }}
            .stButton > button,
            div[data-testid="stButton"] button,
            .rl-ghost-btn {{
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

        @media (max-width: 480px) {{
            .block-container,
            .stApp:has(.rl-saas-shell-marker) div[data-testid="stMainBlockContainer"],
            .stApp:has(.rl-saas-shell-marker) .main .block-container {{
                padding: 8px 16px 24px 16px !important;
            }}
            .stApp:has(.rl-saas-shell-marker) div[data-testid="stVerticalBlock"] {{
                gap: 12px !important;
            }}
            .rl-page-header {{
                margin: 0 0 12px 0 !important;
                padding-bottom: 12px !important;
            }}
            .rl-glass, .rl-product-card {{
                margin-bottom: 12px !important;
            }}
            /* Mobile signed-in top bar (<=480px): page name flex:1, search icon, compare pill, 40px avatar */
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) {{
                display: flex !important;
                flex-direction: row !important;
                flex-wrap: nowrap !important;
                align-items: center !important;
                justify-content: space-between !important;
                gap: 8px !important;
                width: 100% !important;
                max-width: 100% !important;
                padding: 0 !important;
                margin-bottom: 12px !important;
                box-sizing: border-box !important;
                overflow: hidden !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(:is(.rl-tb-search-desktop,.rl-tb-dl-auth)) {{
                display: none !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-crumb) {{
                flex: 1 1 0% !important;
                min-width: 0 !important;
                min-height: 28px !important;
                height: auto !important;
                width: auto !important;
                max-width: none !important;
                overflow: visible !important;
            }}
            .rl-tb-crumb {{
                flex: 1 1 auto !important;
                min-width: 0 !important;
                min-height: 22px !important;
                max-width: none !important;
                width: 100% !important;
                display: flex !important;
                align-items: center !important;
                white-space: nowrap !important;
                overflow: hidden !important;
                text-overflow: ellipsis !important;
            }}
            .rl-tb-crumb-page {{
                display: block !important;
                width: 100% !important;
                min-width: 0 !important;
                line-height: 1.35 !important;
                white-space: nowrap !important;
                overflow: hidden !important;
                text-overflow: ellipsis !important;
                font-size: 14px !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):not(:has(.rl-tb-crumb)):not(:has(.rl-tb-search-desktop)):not(:has(.rl-tb-dl-auth)) {{
                flex: 0 0 auto !important;
                width: auto !important;
                min-width: 0 !important;
                max-width: none !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-avatar-btn) div[data-testid="stButton"] button {{
                width: 40px !important;
                min-width: 40px !important;
                max-width: 40px !important;
                height: 40px !important;
                min-height: 40px !important;
                padding: 0 !important;
                border-radius: 9999px !important;
                display: inline-flex !important;
                align-items: center !important;
                justify-content: center !important;
                flex-shrink: 0 !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.rl-saas-topbar-marker) :is(div[data-testid="column"],div[data-testid="stColumn"]):has(.rl-tb-search-icon-btn) div[data-testid="stButton"] button {{
                width: 40px !important;
                min-width: 40px !important;
                max-width: 40px !important;
                height: 40px !important;
                min-height: 40px !important;
                padding: 0 !important;
                border-radius: 9999px !important;
                flex-shrink: 0 !important;
            }}
            .rl-tb-tray-pill {{
                height: 40px !important;
                padding: 0 10px !important;
                flex-shrink: 0 !important;
            }}
            /* Welcome banner: Try it + Dismiss X in ONE row on mobile */
            [data-testid="stMain"] div[data-testid="stHorizontalBlock"]:has(.rl-home-banner) {{
                display: flex !important;
                flex-direction: row !important;
                flex-wrap: wrap !important;
                align-items: center !important;
                gap: 8px !important;
            }}
            [data-testid="stMain"] div[data-testid="stHorizontalBlock"]:has(.rl-home-banner) > :is(div[data-testid="column"],div[data-testid="stColumn"]):first-child {{
                flex: 1 1 100% !important;
                width: 100% !important;
                max-width: 100% !important;
                margin-bottom: 0 !important;
            }}
            [data-testid="stMain"] div[data-testid="stHorizontalBlock"]:has(.rl-home-banner) > :is(div[data-testid="column"],div[data-testid="stColumn"]):nth-child(2) {{
                flex: 1 1 0% !important;
                min-width: 0 !important;
                width: auto !important;
                max-width: none !important;
                margin-bottom: 0 !important;
            }}
            [data-testid="stMain"] div[data-testid="stHorizontalBlock"]:has(.rl-home-banner) > :is(div[data-testid="column"],div[data-testid="stColumn"]):nth-child(2) div[data-testid="stButton"] button {{
                width: 100% !important;
                height: 44px !important;
                min-height: 44px !important;
            }}
            [data-testid="stMain"] div[data-testid="stHorizontalBlock"]:has(.rl-home-banner) > :is(div[data-testid="column"],div[data-testid="stColumn"]):nth-child(3) {{
                flex: 0 0 44px !important;
                width: 44px !important;
                min-width: 44px !important;
                max-width: 44px !important;
                margin-bottom: 0 !important;
            }}
            [data-testid="stMain"] div[data-testid="stHorizontalBlock"]:has(.rl-home-banner) > :is(div[data-testid="column"],div[data-testid="stColumn"]):nth-child(3) div[data-testid="stButton"] button {{
                width: 44px !important;
                min-width: 44px !important;
                max-width: 44px !important;
                height: 44px !important;
                min-height: 44px !important;
                padding: 0 !important;
            }}
            /* Category filter: horizontally scrollable single chip row on mobile */
            [data-testid="stMain"] div[data-testid="stRadio"] div[role="radiogroup"] {{
                display: flex !important;
                flex-direction: row !important;
                flex-wrap: nowrap !important;
                align-items: center !important;
                gap: 8px !important;
                overflow-x: auto !important;
                overflow-y: hidden !important;
                -webkit-overflow-scrolling: touch;
                scrollbar-width: none !important;
                -ms-overflow-style: none !important;
                padding-bottom: 2px !important;
                width: 100% !important;
            }}
            [data-testid="stMain"] div[data-testid="stRadio"] div[role="radiogroup"]::-webkit-scrollbar {{
                display: none !important;
                width: 0 !important;
                height: 0 !important;
            }}
            [data-testid="stMain"] div[data-testid="stRadio"] div[role="radiogroup"] > div {{
                flex: 0 0 auto !important;
                width: auto !important;
            }}
            [data-testid="stMain"] div[data-testid="stRadio"] div[role="radiogroup"] label {{
                flex: 0 0 auto !important;
                width: auto !important;
                white-space: nowrap !important;
                border-radius: 9999px !important;
                padding: 0.4rem 0.9rem !important;
                min-height: 36px !important;
                background: var(--panel) !important;
                border: 1px solid var(--border) !important;
                color: var(--muted) !important;
                margin: 0 !important;
            }}
            [data-testid="stMain"] div[data-testid="stRadio"] div[role="radiogroup"] label > div:first-child > div:first-child:not([data-testid="stMarkdownContainer"]) {{
                display: none !important;
            }}
            [data-testid="stMain"] div[data-testid="stRadio"] div[role="radiogroup"] > div[data-selected="true"] label,
            [data-testid="stMain"] div[data-testid="stRadio"] div[role="radiogroup"] label:is([data-checked="true"],:has(input:checked)) {{
                background: var(--panel-2) !important;
                border-color: var(--accent) !important;
                color: var(--text) !important;
            }}
        }}

        @media (max-width: 390px) {{
            .rl-glass, .rl-glass-strong, .rl-preview-wide, .rl-step-card, .rl-bento-card, .rl-home-banner, .rl-product-card {{
                padding: 0.9rem !important;
            }}
            .rl-tb-crumb {{
                font-size: 13px !important;
            }}
            .rl-tb-tray-pill {{
                padding: 0 0.5rem !important;
                font-size: 12px !important;
            }}
            div[data-testid="stLinkButton"] a, div[data-baseweb="select"] > div {{
                min-height: 40px !important;
            }}
            .rl-ext-link {{
                min-height: 40px !important;
                display: inline-flex !important;
                align-items: center !important;
            }}
            .stApp:has(.rl-saas-shell-marker) .main .block-container {{
                padding: 8px 16px 24px 16px !important;
            }}
            html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
                overflow-x: hidden !important;
                max-width: 100vw !important;
            }}
        }}

{polish_css}
        /* Accessibility: Prefers Reduced Motion */
        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation: none !important;
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
                scroll-behavior: auto !important;
            }}
            .rl-bg-orb, .rl-float-chip, .rl-bar-animated-pos, .rl-marquee-inner, .rl-reveal {{
                animation: none !important;
                transform: none !important;
                opacity: 1 !important;
            }}
            {_POLISH_STATIC_CSS}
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
    # Non-blocking Google Fonts with display=swap; critical layout paints with system fallbacks immediately
    if hasattr(st, "html"):
        st.html(
            '<link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap">'
        )
    if not reduce_effects:
        orbs_html = (
            '<div class="rl-bg-orb-container" aria-hidden="true">'
            '<div class="rl-bg-orb rl-orb-purple"></div>'
            '<div class="rl-bg-orb rl-orb-cyan"></div>'
            '<div class="rl-bg-orb rl-orb-magenta"></div>'
            '</div>'
        )
        st.markdown(orbs_html, unsafe_allow_html=True)


def get_sidebar_logo_svg() -> str:
    """Returns the inline lens+star SVG logo mark using tokens from THEME_TOKENS."""
    accent_2 = THEME_TOKENS.get("--accent-2", "#7138F5")
    cyan = THEME_TOKENS.get("--cyan", "#22D3EE")
    text = THEME_TOKENS.get("--text", "#F5F4FF")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="26" height="26">'
        f'<rect width="512" height="512" rx="112" fill="{accent_2}"/>'
        '<circle cx="226" cy="226" r="118" fill="rgba(255,255,255,0.10)" stroke="#FFFFFF" stroke-width="28"/>'
        f'<line x1="316" y1="316" x2="402" y2="402" stroke="{cyan}" stroke-width="36" stroke-linecap="round"/>'
        f'<path fill="{text}" d="M226 150 l20.5 41.6 45.9 6.7 -33.2 32.4 7.8 45.7 -41-21.6 -41 21.6 7.8-45.7 -33.2-32.4 45.9-6.7z"/>'
        '</svg>'
    )


def get_page_header_html(section_label: str, title: str, description: str) -> str:
    """Returns consistent SaaS page header HTML: uppercase kicker -> 28px title -> muted 1-line description."""
    esc_kicker = html.escape(str(section_label).upper())
    esc_title = html.escape(str(title))
    esc_desc = html.escape(str(description))
    return (
        '<div class="rl-page-header">'
        f'<div class="rl-page-kicker">{esc_kicker}</div>'
        f'<h1 class="rl-page-title">{esc_title}</h1>'
        f'<p class="rl-page-desc">{esc_desc}</p>'
        '</div>'
    )


def render_page_header(section_label: str, title: str, description: str) -> None:
    """Renders the unified flat SaaS page header on dashboard views."""
    st.markdown(get_page_header_html(section_label, title, description), unsafe_allow_html=True)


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
    raw_val = str(value).strip()
    num_match = re.fullmatch(r"\d+(?:,\d{3})*", raw_val)
    if num_match and int(raw_val.replace(",", "")) > 0:
        target_int = int(raw_val.replace(",", ""))
        val_html = (
            f'<div class="rl-kpi-value rl-kpi-num" style="--rl-to: {target_int};">'
            f'<span class="rl-kpi-raw">{esc_val}</span></div>'
        )
    else:
        val_html = f'<div class="rl-kpi-value">{esc_val}</div>'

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
            {val_html}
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
