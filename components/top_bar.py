"""
ReviewLens Slim Top Bar Component.
Renders consistent branding, navigation links, and "Download app" trigger
across both the login/landing experience and the authenticated workspace.
"""

import html
from typing import Optional, Dict, Any
import streamlit as st

from components.install_page import show_install_dialog


def get_top_bar_html(
    is_authenticated: bool = False,
    user: Optional[Dict[str, Any]] = None,
    compare_count: int = 0
) -> str:
    """
    Generates the HTML representation for the slim top bar.
    Contains "Download app" marker on both login and signed-in screens.
    """
    if is_authenticated and user and user.get("authenticated"):
        u_name = html.escape(str(user.get("display_name", "Shopper")))
        user_badge_html = (
            f'<div style="background: rgba(52, 211, 153, 0.12); border: 1px solid rgba(52, 211, 153, 0.35); '
            f'padding: 0.35rem 0.85rem; border-radius: 9999px; font-size: 0.82rem; font-weight: 600; '
            f'color: #34D399; display: inline-flex; align-items: center; gap: 0.4rem;">'
            f'<span>👤 {u_name}</span>'
            f'<span style="background: #34D399; color: #0E0B1F; font-size: 0.7rem; padding: 0.05rem 0.4rem; border-radius: 6px; font-weight: 800;">VERIFIED</span>'
            f'</div>'
        )
        compare_badge_html = (
            f'<div style="background: rgba(155, 92, 255, 0.12); border: 1px solid rgba(155, 92, 255, 0.35); '
            f'padding: 0.35rem 0.85rem; border-radius: 9999px; font-size: 0.82rem; font-weight: 600; '
            f'color: #F5F4FF; display: inline-flex; align-items: center; gap: 0.4rem;">'
            f'<span>⚔️ Tray: <b>{compare_count}</b></span>'
            f'</div>'
        )
        actions_html = (
            f'<div style="display: flex; align-items: center; gap: 0.65rem; flex-wrap: wrap;">'
            f'{user_badge_html}'
            f'{compare_badge_html}'
            f'<span class="rl-dl-app-tag" style="display: inline-flex; align-items: center; gap: 0.35rem; font-size: 0.82rem; color: var(--accent); font-weight: 600; border: 1px solid var(--accent); padding: 0.35rem 0.85rem; border-radius: var(--radius);">'
            f'📲 Download app'
            f'</span>'
            f'</div>'
        )
    else:
        actions_html = (
            f'<div style="display: flex; align-items: center; gap: 0.75rem; flex-wrap: wrap;">'
            f'<span style="font-size: 0.86rem; color: var(--muted); font-weight: 500;">Log in</span>'
            f'<span style="font-size: 0.86rem; color: var(--text); font-weight: 600;">Create account</span>'
            f'<span class="rl-dl-app-tag" style="display: inline-flex; align-items: center; gap: 0.35rem; font-size: 0.82rem; color: var(--accent); font-weight: 600; border: 1px solid var(--accent); padding: 0.35rem 0.85rem; border-radius: var(--radius);">'
            f'📲 Download app'
            f'</span>'
            f'</div>'
        )

    return (
        f'<div class="rl-top-bar">'
        f'<div class="rl-top-bar-brand" aria-label="ReviewLens">'
        f'<div class="rl-star-logo">★</div>'
        f'<div class="rl-brand-name" aria-label="ReviewLens">Review<span>Lens</span></div>'
        f'</div>'
        f'<div class="rl-top-bar-actions">'
        f'{actions_html}'
        f'</div>'
        f'</div>'
    )


def render_top_bar(
    is_authenticated: bool = False,
    user: Optional[Dict[str, Any]] = None,
    compare_count: int = 0,
    app_url: str = "https://reviewlens.streamlit.app"
) -> None:
    """
    Renders the responsive top bar with branding and actions:
    - On login screen: Logo on left; "Log in", "Create account", and "Download app" button on right.
    - On signed-in screen: Logo on left; user status pill, compare count, and "Download app" button on right.
    """
    col_brand, col_actions = st.columns([1.2, 2.8])

    with col_brand:
        brand_html = (
            '<div class="rl-top-bar-brand" aria-label="ReviewLens" style="padding: 0.2rem 0;">'
            '<div class="rl-star-logo">★</div>'
            '<div class="rl-brand-name" aria-label="ReviewLens">Review<span>Lens</span></div>'
            '</div>'
        )
        st.markdown(brand_html, unsafe_allow_html=True)

    with col_actions:
        if not is_authenticated:
            cb_space, cb_login, cb_signup, cb_dl = st.columns([0.6, 1.0, 1.3, 1.4])
            with cb_login:
                if st.button("Log in", key="tb_btn_login", use_container_width=True):
                    st.session_state["auth_mode"] = "login"
                    st.rerun()
            with cb_signup:
                if st.button("Create account", key="tb_btn_signup", use_container_width=True):
                    st.session_state["auth_mode"] = "signup"
                    st.rerun()
            with cb_dl:
                if st.button("📲 Download app", key="tb_btn_dl_login", use_container_width=True):
                    show_install_dialog(app_url)
        else:
            u_name = html.escape(str(user.get("display_name", "Shopper"))) if user else "Shopper"
            user_badge_html = (
                f'<div style="background: rgba(52, 211, 153, 0.12); border: 1px solid rgba(52, 211, 153, 0.35); '
                f'padding: 0.35rem 0.65rem; border-radius: 9999px; font-size: 0.8rem; font-weight: 600; '
                f'color: #34D399; display: inline-flex; align-items: center; gap: 0.35rem; white-space: nowrap; margin-top: 0.2rem;">'
                f'<span>👤 {u_name}</span>'
                f'<span style="background: #34D399; color: #0E0B1F; font-size: 0.68rem; padding: 0.05rem 0.35rem; border-radius: 6px; font-weight: 800;">VERIFIED</span>'
                f'</div>'
            )
            compare_badge_html = (
                f'<div style="background: rgba(155, 92, 255, 0.12); border: 1px solid rgba(155, 92, 255, 0.35); '
                f'padding: 0.35rem 0.65rem; border-radius: 9999px; font-size: 0.8rem; font-weight: 600; '
                f'color: #F5F4FF; display: inline-flex; align-items: center; gap: 0.35rem; white-space: nowrap; margin-top: 0.2rem;">'
                f'<span>⚔️ Tray: <b>{compare_count}</b></span>'
                f'</div>'
            )
            cb_space, cb_user, cb_tray, cb_dl = st.columns([0.1, 1.7, 1.1, 1.3])
            with cb_user:
                st.markdown(user_badge_html, unsafe_allow_html=True)
            with cb_tray:
                st.markdown(compare_badge_html, unsafe_allow_html=True)
            with cb_dl:
                if st.button("📲 Download app", key="tb_btn_dl_auth", use_container_width=True):
                    show_install_dialog(app_url)
