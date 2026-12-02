"""
ReviewLens Slim Top Bar Component.
Renders consistent branding, navigation links, and "Download app" trigger
across both the login/landing experience and the authenticated workspace.
"""

import html
from typing import Optional, Dict, Any, Callable
import streamlit as st

from components.install_page import show_install_dialog
from modules.app_config import get_app_url, get_pwa_url, is_running_as_app


def _format_breadcrumb_page(active_nav: str) -> str:
    """Normalizes a nav_view label into a concise breadcrumb page title."""
    nav = str(active_nav or "Home").strip()
    if nav in ("🏠 Home / Discovery", "🏠 Product Explorer & Storefront"):
        return "Home"
    parts = nav.split(" ", 1)
    if len(parts) == 2 and not parts[0].isascii():
        return parts[1].strip()
    return nav


def _on_topbar_product_search() -> None:
    """Transfers the top-bar product search query to the catalogue explorer and navigates there."""
    query = str(st.session_state.get("tb_product_search", "")).strip()
    if query:
        st.session_state["catalogue_search_query"] = query
        st.session_state["nav_view"] = "🛍️ All Products"
        st.session_state["pending_nav"] = "🛍️ All Products"


def get_top_bar_html(
    is_authenticated: bool = False,
    user: Optional[Dict[str, Any]] = None,
    compare_count: int = 0,
    active_nav: str = "Home",
) -> str:
    """
    Generates the HTML representation for the slim top bar.
    Login screen keeps branding + text links + 'Download app';
    Signed-in shell shows breadcrumb 'ReviewLens / <page>', product search,
    compare tray pill, 'Install app', and user avatar.
    """
    pwa_url = get_pwa_url()
    running_app = is_running_as_app()
    if is_authenticated and user and user.get("authenticated"):
        u_name = html.escape(str(user.get("display_name", "Shopper")))
        avatar_letter = html.escape(str(user.get("avatar_letter", (u_name[:1] or "U"))).upper())
        page_label = html.escape(_format_breadcrumb_page(active_nav))
        install_btn_html = (
            ""
            if running_app
            else f'<a href="{pwa_url}" target="_blank" class="rl-tb-btn-accent rl-tb-dl-auth" style="background: var(--accent); color: var(--text); border: none; border-radius: 8px; height: 32px; padding: 0 0.85rem; font-size: 13px; font-weight: 600; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center;">Install app</a>'
        )
        return (
            f'<div class="rl-top-bar rl-saas-topbar">'
            f'<div class="rl-tb-crumb" aria-label="Breadcrumb">'
            f'<span class="rl-tb-crumb-prefix">Review<span>Lens</span> / </span>'
            f'<span class="rl-tb-crumb-page">{page_label}</span>'
            f'</div>'
            f'<div class="rl-tb-search-desktop">'
            f'<input type="search" placeholder="Search products..." aria-label="Search products" '
            f'style="background: var(--panel); border: 1px solid var(--border); color: var(--text); '
            f'border-radius: 8px; height: 32px; padding: 0 0.75rem; font-size: 13px;" />'
            f'</div>'
            f'<div class="rl-top-bar-actions" style="display: flex; align-items: center; gap: 0.55rem; flex-wrap: nowrap;">'
            f'<div class="rl-tb-tray-pill"><span>⚔️ {compare_count}/3</span></div>'
            f'{install_btn_html}'
            f'<span class="rl-sb-avatar" title="{u_name}" aria-label="{u_name}">{avatar_letter}</span>'
            f'</div>'
            f'</div>'
        )
    else:
        dl_login_html = (
            ""
            if running_app
            else f'<a href="{pwa_url}" target="_blank" class="rl-tb-btn-accent" style="background: var(--accent); color: var(--text); border: none; border-radius: 9999px; height: 36px; padding: 0 1rem; font-size: 13.5px; font-weight: 600; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center;">📥 Download app</a>'
        )
        actions_html = (
            f'<div class="rl-top-bar-actions" style="display: flex; align-items: center; gap: 0.85rem; flex-wrap: wrap;">'
            f'<a href="#login" class="rl-tb-link" style="font-size: 14px; color: var(--muted); text-decoration: none; font-weight: 500;">Log in</a>'
            f'<a href="#signup" class="rl-tb-link rl-tb-signup" style="font-size: 14px; color: var(--muted); text-decoration: none; font-weight: 500;">Create account</a>'
            f'{dl_login_html}'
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
    app_url: Optional[str] = None,
    active_nav: str = "Home",
    on_navigate: Optional[Callable[[str], None]] = None,
) -> None:
    """
    Renders the responsive slim top bar:
    - On login screen: Branding on left; ONE 'Download app' accent pill on right (untouched).
    - On signed-in screen: Breadcrumb on left, compact product search in middle,
      compare tray pill, Install app button, and user avatar on right.
    """
    if not app_url:
        app_url = get_app_url()
    pwa_url = get_pwa_url()
    running_app = is_running_as_app()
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
            if not running_app:
                st.markdown('<div class="rl-tb-dl-wrap" style="display: flex; justify-content: flex-end; align-items: center;">', unsafe_allow_html=True)
                if st.button("📥 Download app", key="tb_btn_dl_login", type="primary", use_container_width=True):
                    show_install_dialog(app_url, pwa_shell_url=pwa_url)
                st.markdown('</div>', unsafe_allow_html=True)
    else:
        u_name = html.escape(str(user.get("display_name", "Shopper"))) if user else "Shopper"
        avatar_letter = html.escape(str(user.get("avatar_letter", (u_name[:1] or "U")))).upper() if user else "U"
        page_label = html.escape(_format_breadcrumb_page(active_nav))

        def _go(target: str) -> None:
            if on_navigate:
                on_navigate(target)
            else:
                st.session_state["nav_view"] = target
                st.session_state["pending_nav"] = target
                st.rerun()

        if running_app:
            col_crumb, col_search_desk, col_search_mob, col_tray, col_avatar = st.columns([2.4, 2.0, 0.5, 0.7, 0.45])
            col_dl = None
        else:
            col_crumb, col_search_desk, col_search_mob, col_tray, col_dl, col_avatar = st.columns([2.2, 2.0, 0.5, 0.7, 0.95, 0.45])
        with col_crumb:
            st.markdown(
                '<div class="rl-saas-topbar-marker" style="display:none;"></div>'
                '<div class="rl-tb-crumb">'
                '<span class="rl-tb-crumb-prefix">ReviewLens / </span>'
                f'<span class="rl-tb-crumb-page">{page_label}</span>'
                '</div>',
                unsafe_allow_html=True,
            )
        with col_search_desk:
            st.markdown('<div class="rl-tb-search-desktop" style="display:none;"></div>', unsafe_allow_html=True)
            st.text_input(
                "Search products",
                placeholder="🔍 Search products...",
                key="tb_product_search",
                label_visibility="collapsed",
                on_change=_on_topbar_product_search,
            )
        with col_search_mob:
            st.markdown('<div class="rl-tb-search-mobile rl-tb-search-icon-btn" style="display:none;"></div>', unsafe_allow_html=True)
            if st.button("🔍", key="tb_btn_search_mobile", help="Search products"):
                _go("🛍️ All Products")
        with col_tray:
            st.markdown(
                f'<div class="rl-tb-tray-pill" title="Products in comparison tray">'
                f'<span>⚔️ {compare_count}/3</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        if col_dl is not None:
            with col_dl:
                st.markdown('<div class="rl-tb-dl-auth" style="display:none;"></div>', unsafe_allow_html=True)
                if st.button("Install app", key="tb_btn_dl_auth", type="primary"):
                    if active_nav == "📲 Install App":
                        prev_v = st.session_state.get("pre_install_nav_view", "🏠 Product Explorer & Storefront")
                        _go("🏠 Product Explorer & Storefront" if prev_v == "📲 Install App" else prev_v)
                    else:
                        st.session_state["pre_install_nav_view"] = active_nav
                        _go("📲 Install App")
        with col_avatar:
            st.markdown('<div class="rl-tb-avatar-btn" style="display:none;"></div>', unsafe_allow_html=True)
            if st.button(avatar_letter, key="tb_btn_avatar", help=f"{u_name} — Profile"):
                if active_nav == "🔐 Sign In / Profile":
                    prev_v = st.session_state.get("pre_profile_nav_view", "🏠 Product Explorer & Storefront")
                    _go("🏠 Product Explorer & Storefront" if prev_v == "🔐 Sign In / Profile" else prev_v)
                else:
                    st.session_state["pre_profile_nav_view"] = active_nav
                    _go("🔐 Sign In / Profile")
