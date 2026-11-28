"""
ReviewLens Linear-Style Minimal Dark Shared Design System.
Defines unified CSS variables, flat panels, KPI card builders,
and Plotly chart layout for a precision dark engineering tool aesthetic.
"""

import html
from typing import Any, Dict, Optional, Union
import streamlit as st

# Core theme tokens conforming to Linear-style minimal dark specifications
THEME_TOKENS: Dict[str, str] = {
    "--bg": "#08090A",
    "--panel": "#0F1011",
    "--panel-2": "#141516",
    "--border": "rgba(255, 255, 255, 0.08)",
    "--border-strong": "rgba(255, 255, 255, 0.14)",
    "--text": "#F7F8F8",
    "--muted": "#8A8F98",
    "--faint": "#62666D",
    "--accent": "#9B5CFF",
    "--pos": "#34D399",
    "--neg": "#F87171",
    "--mixed": "#FBBF24",
    "--radius": "8px",
}

CHART_COLOURWAY = ["#9B5CFF", "#34D399", "#FBBF24", "#F87171", "#22D3EE", "#F472B6"]


def get_theme_css(reduce_effects: bool = False) -> str:
    """
    Generates the global stylesheet for ReviewLens adhering to Linear-style minimal dark design.
    Supports reduce_effects toggle for low-power or low-end mobile devices.
    """
    blur_val = "0px"
    backdrop_filter = "none"

    return f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

        :root {{
            --bg: #08090A;
            --panel: #0F1011;
            --panel-2: #141516;
            --border: rgba(255, 255, 255, 0.08);
            --border-strong: rgba(255, 255, 255, 0.14);
            --text: #F7F8F8;
            --muted: #8A8F98;
            --faint: #62666D;
            --accent: #9B5CFF;
            --pos: #34D399;
            --neg: #F87171;
            --mixed: #FBBF24;
            --radius: 8px;
            --blur: {blur_val};

            /* Backward compatibility aliases */
            --bg2: #0F1011;
            --glass: #0F1011;
            --glass-strong: #141516;
            --border-hover: rgba(255, 255, 255, 0.14);
            --primary: #9B5CFF;
            --primary-2: #9B5CFF;
        }}

        /* Base Typography */
        html, body, [class*="css"], .stApp {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
            color: var(--text) !important;
            background-color: var(--bg) !important;
            background-image: none !important;
            font-size: 14.5px;
            line-height: 1.5;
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
           LINEAR-STYLE FLAT PANELS & TILES
           ==================================================== */
        .rl-glass {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            box-shadow: none !important;
            padding: 1.15rem !important;
            color: var(--text) !important;
            transition: border-color 0.15s ease, background 0.15s ease !important;
            position: relative;
            margin-bottom: 0.85rem;
            backdrop-filter: {backdrop_filter} !important;
            -webkit-backdrop-filter: {backdrop_filter} !important;
        }}

        .rl-glass:hover {{
            border-color: var(--border-strong) !important;
            background: #111214 !important;
        }}

        .rl-glass-strong {{
            background: var(--panel-2) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: var(--radius) !important;
            box-shadow: none !important;
            padding: 1.25rem !important;
            color: var(--text) !important;
            margin-bottom: 0.95rem;
            backdrop-filter: {backdrop_filter} !important;
            -webkit-backdrop-filter: {backdrop_filter} !important;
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
            background: rgba(52, 211, 153, 0.08) !important;
            border: 1px solid rgba(52, 211, 153, 0.25) !important;
        }}
        .rl-chip-neg {{
            color: var(--neg) !important;
            background: rgba(248, 113, 113, 0.08) !important;
            border: 1px solid rgba(248, 113, 113, 0.25) !important;
        }}
        .rl-chip-mixed {{
            color: var(--mixed) !important;
            background: rgba(251, 191, 36, 0.08) !important;
            border: 1px solid rgba(251, 191, 36, 0.25) !important;
        }}
        .rl-chip-neutral {{
            color: var(--muted) !important;
            background: rgba(255, 255, 255, 0.04) !important;
            border: 1px solid var(--border) !important;
        }}

        /* Metric cards and panels styled with flat minimal design */
        .metric-card, .topic-card, .aspect-card, .layer-card, .spec-box {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            padding: 1.15rem !important;
            box-shadow: none !important;
            margin-bottom: 0.85rem !important;
            transition: border-color 0.15s ease !important;
            backdrop-filter: none !important;
            -webkit-backdrop-filter: none !important;
        }}
        .metric-card:hover, .topic-card:hover, .aspect-card:hover {{
            border-color: var(--border-strong) !important;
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
            background-image: radial-gradient(circle at 50% 0%, rgba(155, 92, 255, 0.08) 0%, transparent 70%) !important;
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
            background: rgba(255, 255, 255, 0.04);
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
            border-color: var(--border-strong);
            color: #FFFFFF;
        }}

        .fig-tag {{
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 10.5px !important;
            font-weight: 700 !important;
            letter-spacing: 0.08em !important;
            color: var(--muted) !important;
            background: rgba(255, 255, 255, 0.04) !important;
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
            background: rgba(255, 255, 255, 0.04) !important;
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
           FLAT SIDEBAR & NAVIGATION ITEMS
           ==================================================== */
        div[data-testid="stSidebarNav"],
        ul[data-testid="stSidebarNavItems"],
        div[data-testid="stSidebarNavSeparator"],
        [data-testid="stSidebarNav"] *,
        nav[data-testid="stSidebarNav"] {{
            display: none !important;
        }}

        section[data-testid="stSidebar"] {{
            background: var(--bg) !important;
            border-right: 1px solid var(--border) !important;
            box-shadow: none !important;
            backdrop-filter: none !important;
            -webkit-backdrop-filter: none !important;
        }}

        section[data-testid="stSidebar"] .block-container {{
            padding-top: 1.2rem !important;
            padding-bottom: 2rem !important;
        }}

        /* Radio Navigation and Sidebar Buttons */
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
            transition: all 0.15s ease !important;
            cursor: pointer !important;
            display: flex !important;
            align-items: center !important;
            min-height: 38px !important;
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
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button:not([kind="primary"]) {{
            background: transparent !important;
            border: 1px solid transparent !important;
            color: var(--muted) !important;
            box-shadow: none !important;
            text-align: left !important;
            justify-content: flex-start !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] button:not([kind="primary"]):hover {{
            background: var(--panel) !important;
            border-color: var(--border) !important;
            color: var(--text) !important;
        }}

        /* ====================================================
           MINIMAL FORM CONTROLS & BUTTONS
           ==================================================== */
        div[data-testid="stTextInput"] input,
        div[data-testid="stTextArea"] textarea,
        div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            color: var(--text) !important;
            font-family: inherit !important;
            min-height: 40px !important;
            font-size: 14px !important;
            transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
        }}
        div[data-testid="stTextInput"] input:focus,
        div[data-testid="stTextArea"] textarea:focus,
        div[data-testid="stSelectbox"] div[data-baseweb="select"] > div:focus-within {{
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
            background: #8B4AEF !important;
            border-color: #8B4AEF !important;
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
            border-color: var(--border-strong) !important;
            color: #FFFFFF !important;
        }}

        /* Streamlit Alerts styled as flat panels */
        div[data-testid="stAlert"] {{
            background: var(--panel) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius) !important;
            box-shadow: none !important;
            color: var(--text) !important;
        }}

        /* Expanders */
        details {{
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

        /* ====================================================
           MOBILE RESPONSIVENESS (<= 768px & 390px)
           ==================================================== */
        @media (max-width: 768px) {{
            .block-container {{
                padding-left: 0.9rem !important;
                padding-right: 0.9rem !important;
                padding-top: 1rem !important;
                max-width: 100% !important;
            }}
            div[data-testid="column"],
            div[data-testid="stColumn"] {{
                width: 100% !important;
                flex: 1 1 100% !important;
                min-width: 100% !important;
                margin-bottom: 0.6rem !important;
            }}
            .rl-kpi-value {{
                font-size: 1.55rem !important;
            }}
            .stButton > button,
            div[data-testid="stButton"] button {{
                width: 100% !important;
                min-height: 44px !important;
            }}
        }}

        @media (max-width: 390px) {{
            .rl-glass, .rl-glass-strong {{
                padding: 1rem !important;
            }}
            html, body {{
                overflow-x: hidden !important;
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
    Renders the unified Linear-style theme CSS into Streamlit.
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
    Wraps content inside a flat panel container (.rl-glass).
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
    Builds a minimal flat KPI tile with tabular number formatting and semantic chip.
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
    Styles a Plotly figure to harmonize with the Linear-style minimal dark identity:
    - Transparent paper and plot background
    - Font family 'Inter' with #F7F8F8 font color
    - Thin gridlines rgba(255, 255, 255, 0.06)
    - ReviewLens colorway [#9B5CFF, #34D399, #FBBF24, #F87171, #22D3EE, #F472B6]
    - Dark panel hover labels with subtle border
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
                color="#F7F8F8",
                size=12
            ),
            margin=dict(l=20, r=20, t=32, b=20),
            legend=dict(
                bgcolor="rgba(15, 16, 17, 0.8)",
                bordercolor="rgba(255, 255, 255, 0.08)",
                borderwidth=1,
                font=dict(family="'Inter', sans-serif", color="#F7F8F8", size=11)
            ),
            hoverlabel=dict(
                bgcolor="#141516",
                bordercolor="rgba(255, 255, 255, 0.14)",
                font=dict(family="'Inter', sans-serif", color="#FFFFFF", size=12)
            )
        )

        fig.update_xaxes(
            gridcolor="rgba(255, 255, 255, 0.06)",
            zerolinecolor="rgba(255, 255, 255, 0.1)",
            tickfont=dict(color="#8A8F98", size=11)
        )
        fig.update_yaxes(
            gridcolor="rgba(255, 255, 255, 0.06)",
            zerolinecolor="rgba(255, 255, 255, 0.1)",
            tickfont=dict(color="#8A8F98", size=11)
        )
    except Exception:
        pass

    return fig
