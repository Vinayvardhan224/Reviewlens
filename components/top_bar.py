"""
ReviewLens Slim Top Bar Component.
Renders consistent branding, navigation links, and "Download app" trigger
across both the login/landing experience and the authenticated workspace.
"""

import html
from typing import Optional, Dict, Any
import streamlit as st

from components.install_page import show_install_dialog
from modules.app_config import get_app_url, get_pwa_url


def get_top_bar_html(
    is_authenticated: bool = False,
    user: Optional[Dict[str, Any]] = None,
    compare_count: int = 0
) -> str:
    """
    Generates the HTML representation for the slim 64px top bar.
    Contains exactly one accent pill button ("Download app") alongside text links.
    """
    pwa_url = get_pwa_url()
    if is_authenticated and user and user.get("authenticated"):
        u_name = html.escape(str(user.get("display_name", "Shopper")))
        user_badge_html = (
            f'<div class="rl-user-pill" style="background: rgba(52, 211, 153, 0.12); border: 1px solid rgba(52, 211, 153, 0.35); '
            f'padding: 0.35rem 0.85rem; border-radius: 9999px; font-size: 0.82rem; font-weight: 600; '
            f'color: var(--pos); display: inline-flex; align-items: center; gap: 0.4rem;">'
            f'<span>👤 {u_name}</span>'
            f'<span style="background: var(--pos); color: var(--bg); font-size: 0.7rem; padding: 0.05rem 0.4rem; border-radius: 6px; font-weight: 800;">VERIFIED</span>'
            f'</div>'
        )
        compare_badge_html = (
            f'<div class="rl-tray-pill" style="background: rgba(155, 92, 255, 0.12); border: 1px solid rgba(155, 92, 255, 0.35); '
            f'padding: 0.35rem 0.85rem; border-radius: 9999px; font-size: 0.82rem; font-weight: 600; '
            f'color: var(--text); display: inline-flex; align-items: center; gap: 0.4rem;">'
            f'<span>⚔️ Tray: <b>{compare_count}</b></span>'
            f'</div>'
        )
        actions_html = (
            f'<div class="rl-top-bar-actions" style="display: flex; align-items: center; gap: 0.65rem; flex-wrap: wrap;">'
            f'{user_badge_html}'
            f'{compare_badge_html}'
            f'<a href="{pwa_url}" target="_blank" class="rl-tb-btn-accent" style="background: var(--accent); color: var(--text); border: none; border-radius: 9999px; height: 36px; padding: 0 1rem; font-size: 13.5px; font-weight: 600; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center;">📥 Download app</a>'
            f'</div>'
        )
    else:
        actions_html = (
            f'<div class="rl-top-bar-actions" style="display: flex; align-items: center; gap: 0.85rem; flex-wrap: wrap;">'
            f'<a href="#login" class="rl-tb-link" style="font-size: 14px; color: var(--muted); text-decoration: none; font-weight: 500;">Log in</a>'
            f'<a href="#signup" class="rl-tb-link rl-tb-signup" style="font-size: 14px; color: var(--muted); text-decoration: none; font-weight: 500;">Create account</a>'
            f'<a href="{pwa_url}" target="_blank" class="rl-tb-btn-accent" style="background: var(--accent); color: var(--text); border: none; border-radius: 9999px; height: 36px; padding: 0 1rem; font-size: 13.5px; font-weight: 600; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center;">📥 Download app</a>'
            f'</div>'
        )

    return (
        f'<div class="rl-top-bar">'
        f'<div class="rl-top-bar-brand" aria-label="ReviewLens">'
        f'<div class="rl-star-logo">★</div>'
        f'<div class="rl-brand-name" aria-label="ReviewLens">Review<span>Lens</span></div>'
        f'</div>'
        f'{actions_html}'
        f'</div>'
    )


def render_top_bar(
    is_authenticated: bool = False,
    user: Optional[Dict[str, Any]] = None,
    compare_count: int = 0,
    app_url: Optional[str] = None
) -> None:
    """
    Renders the responsive slim 64px sticky top bar with branding and actions:
    - On login screen: Logo on left; "Log in" and "Create account" text links, and ONE accent pill button on right.
    - On signed-in screen: Logo on left; user status pill, compare count, and ONE accent pill button on right.
    """
    if not app_url:
        app_url = get_app_url()
    pwa_url = get_pwa_url()
    if not is_authenticated:
        col_brand, col_dl = st.columns([1.4, 1.2])
        with col_brand:
            brand_html = (
                '<div class="rl-top-bar-brand" aria-label="ReviewLens" style="padding: 0.2rem 0;">'
                '<div class="rl-star-logo">★</div>'
                '<div class="rl-brand-name" aria-label="ReviewLens">Review<span>Lens</span></div>'
                '</div>'
            )
            st.markdown(brand_html, unsafe_allow_html=True)
        with col_dl:
            st.markdown('<div class="rl-tb-dl-wrap" style="display: flex; justify-content: flex-end; align-items: center;">', unsafe_allow_html=True)
            if st.button("📥 Download app", key="tb_btn_dl_login", type="primary", use_container_width=True):
                show_install_dialog(app_url, pwa_shell_url=pwa_url)
            st.markdown('</div>', unsafe_allow_html=True)
    else:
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
            u_name = html.escape(str(user.get("display_name", "Shopper"))) if user else "Shopper"
            user_badge_html = (
                f'<div style="background: rgba(52, 211, 153, 0.12); border: 1px solid rgba(52, 211, 153, 0.35); '
                f'padding: 0.35rem 0.65rem; border-radius: 9999px; font-size: 0.8rem; font-weight: 600; '
                f'color: var(--pos); display: inline-flex; align-items: center; gap: 0.35rem; white-space: nowrap; margin-top: 0.2rem;">'
                f'<span>👤 {u_name}</span>'
                f'<span style="background: var(--pos); color: var(--bg); font-size: 0.68rem; padding: 0.05rem 0.35rem; border-radius: 6px; font-weight: 800;">VERIFIED</span>'
                f'</div>'
            )
            compare_badge_html = (
                f'<div style="background: rgba(155, 92, 255, 0.12); border: 1px solid rgba(155, 92, 255, 0.35); '
                f'padding: 0.35rem 0.65rem; border-radius: 9999px; font-size: 0.8rem; font-weight: 600; '
                f'color: var(--text); display: inline-flex; align-items: center; gap: 0.35rem; white-space: nowrap; margin-top: 0.2rem;">'
                f'<span>⚔️ Tray: <b>{compare_count}</b></span>'
                f'</div>'
            )
            cb_space, cb_user, cb_tray, cb_dl = st.columns([0.1, 1.7, 1.1, 1.3])
            with cb_user:
                st.markdown(user_badge_html, unsafe_allow_html=True)
            with cb_tray:
                st.markdown(compare_badge_html, unsafe_allow_html=True)
            with cb_dl:
                st.markdown('<div class="rl-tb-dl-wrap">', unsafe_allow_html=True)
                if st.button("📥 Download app", key="tb_btn_dl_auth", type="primary", use_container_width=True):
                    show_install_dialog(app_url, pwa_shell_url=pwa_url)
                st.markdown('</div>', unsafe_allow_html=True)
