"""
ReviewLens Standalone Application Installation & PWA Guide.
Provides shared installation guide components for Android, iOS, and Desktop platforms
used by both the standalone Install App view and the top-right modal dialog.
"""

import html
import re
from pathlib import Path
from typing import Optional
import streamlit as st

from components.theme import glass_card, kpi_tile
from modules.secrets_util import get_secret, is_demo_mode_enabled
from modules.app_config import get_app_url, get_pwa_url, get_apk_url, DEFAULT_APK_URL, is_running_as_app, is_apk_release_available


def get_pwa_shell_url(default_pwa_url: str = "") -> str:
    """
    Resolves the standalone PWA shell URL hosted on GitHub Pages:
    1. Explicit secret: PWA_URL, REVIEWLENS_PWA_URL, or REVIEWLENS_INSTALL_URL.
    2. Fallback to get_pwa_url() (GitHub Pages: https://vinayvardhan224.github.io/Reviewlens/).
    """
    return (
        get_secret("PWA_URL")
        or get_secret("REVIEWLENS_PWA_URL")
        or get_secret("REVIEWLENS_INSTALL_URL")
        or default_pwa_url
        or get_pwa_url()
    )


def render_install_content(
    app_url: str,
    pwa_shell_url: Optional[str] = None,
    in_dialog: bool = False
) -> None:
    """
    Shared installation content rendering tabs for Android, iPhone / iPad, and Desktop,
    app URL code snippet, QR code (if qrcode available), and direct launch link button.
    Shared between the modal dialog and the dedicated Install App view.
    """
    raw_app_url = str(app_url or "").strip()
    if not raw_app_url:
        raw_app_url = get_app_url()

    if pwa_shell_url is None:
        pwa_shell_url = get_pwa_shell_url()

    safe_app_url = html.escape(raw_app_url, quote=True)
    running_app = is_running_as_app()

    # 1. Android APK Sideload Section (hidden when already running as installed app)
    if not running_app:
        apk_url = get_apk_url()
        apk_size_info = ""
        for candidate_path in [
            Path("android/app/build/outputs/apk/release/app-release.apk"),
            Path("android/ReviewLens.apk"),
            Path("ReviewLens.apk"),
            Path("share_assets/ReviewLens.apk"),
        ]:
            if candidate_path.exists():
                size_mb = candidate_path.stat().st_size / (1024 * 1024)
                apk_size_info = f" • ~{size_mb:.1f} MB"
                break

        sideload_note = (
            "Open the file, allow 'Install from unknown sources' for your browser or file manager; "
            "your phone may show a safety warning because the app is not from the Play Store"
        )

        apk_card_html = f"""
        <div style="margin-bottom: 0.5rem;">
            <div class="rl-tile-title" style="color: var(--pos);">🤖 Android APK{html.escape(apk_size_info)}</div>
            <div style="font-size: 0.92rem; color: var(--text); margin: 0.2rem 0 0.4rem 0;">
                Direct standalone package for Android devices.
            </div>
            <div style="font-size: 0.84rem; color: var(--muted); margin-bottom: 0.4rem; line-height: 1.5;">
                {html.escape(sideload_note)}
            </div>
        </div>
        """
        st.markdown(glass_card(apk_card_html), unsafe_allow_html=True)
        apk_ready = bool(apk_size_info or is_apk_release_available(apk_url))
        st.link_button(
            "Download Android APK",
            apk_url,
            type="primary",
            use_container_width=True,
            disabled=not apk_ready,
        )
        if not apk_ready:
            st.caption(
                "ℹ️ Standalone APK release is not published on GitHub Releases yet — "
                "use **Open installable version** below to install directly from Chrome/Safari without an APK."
            )

        # QR Code for APK link (only when release is live & qrcode installed)
        if apk_ready:
            try:
                import qrcode
                import io

                qr_apk = qrcode.QRCode(
                    version=1,
                    box_size=3 if in_dialog else 4,
                    border=2,
                )
                qr_apk.add_data(apk_url)
                qr_apk.make(fit=True)
                img_apk = qr_apk.make_image(fill_color="#FFFFFF", back_color="#0E0B1F")
                buf_apk = io.BytesIO()
                img_apk.save(buf_apk, format="PNG")
                st.image(buf_apk.getvalue(), caption="Scan to download APK", width=120 if in_dialog else 150)
            except Exception:
                pass

        st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    # 2. Platform Tabs
    tab_android, tab_ios, tab_desktop = st.tabs(
        ["Android", "iPhone / iPad", "Windows / Mac / Linux"]
    )

    with tab_android:
        android_html = f"""
        <div>
            <div class="rl-tile-title" style="color: var(--pos);">🤖 Android (Google Chrome)</div>
            <ol style="margin: 0.5rem 0 0.8rem 1.2rem; padding: 0; color: var(--text); font-size: 0.92rem; line-height: 1.75;">
                <li>Open the app link (<code style="background: var(--panel-2); padding: 2px 6px; border-radius: 4px; color: var(--accent);">{safe_app_url}</code>) or click <strong>Open installable version</strong> below.</li>
                <li>Tap the browser <strong>menu (three dots ⋮)</strong> in the top-right corner.</li>
                <li>Select <strong>"Install app"</strong> or <strong>"Add to Home screen"</strong>.</li>
                <li>Tap <strong>Install</strong> to add ReviewLens to your home screen and app drawer.</li>
            </ol>
            <div style="font-size: 0.8rem; color: var(--muted); margin-top: 0.4rem;">
                ✓ Runs in a dedicated fullscreen container without browser URL bars or navigation clutter.
            </div>
        </div>
        """
        st.markdown(glass_card(android_html), unsafe_allow_html=True)

    with tab_ios:
        ios_html = f"""
        <div>
            <div class="rl-tile-title" style="color: var(--accent);">🍎 iPhone / iPad (Safari only)</div>
            <ol style="margin: 0.5rem 0 0.8rem 1.2rem; padding: 0; color: var(--text); font-size: 0.92rem; line-height: 1.75;">
                <li>Open the app link (<code style="background: var(--panel-2); padding: 2px 6px; border-radius: 4px; color: var(--accent);">{safe_app_url}</code>) or click <strong>Open installable version</strong> below in Safari.</li>
                <li>Tap the <strong>Share button</strong> (the square icon with an arrow pointing up at the bottom).</li>
                <li>Scroll down and tap <strong>"Add to Home Screen"</strong>.</li>
                <li>Tap <strong>Add</strong> in the top-right corner to place ReviewLens on your iOS Home Screen.</li>
            </ol>
            <div style="font-size: 0.8rem; color: var(--muted); margin-top: 0.4rem;">
                ℹ️ Apple iOS requires Safari to pin Progressive Web Apps to your home screen.
            </div>
        </div>
        """
        st.markdown(glass_card(ios_html), unsafe_allow_html=True)

    with tab_desktop:
        desktop_html = f"""
        <div>
            <div class="rl-tile-title" style="color: var(--accent-2);">💻 Windows / Mac / Linux (Chrome, Edge, Brave)</div>
            <ol style="margin: 0.5rem 0 0.8rem 1.2rem; padding: 0; color: var(--text); font-size: 0.92rem; line-height: 1.75;">
                <li>Open the app link (<code style="background: var(--panel-2); padding: 2px 6px; border-radius: 4px; color: var(--accent);">{safe_app_url}</code>) or click <strong>Open installable version</strong> below.</li>
                <li>Click the <strong>Install icon</strong> (computer monitor with a down arrow) in the address bar, or menu (⋮).</li>
                <li>Click <strong>"Install ReviewLens"</strong> when prompted.</li>
                <li>ReviewLens will launch in its own standalone desktop window and create desktop/taskbar shortcuts.</li>
            </ol>
            <div style="font-size: 0.8rem; color: var(--muted); margin-top: 0.4rem;">
                ✓ Enjoy native-like taskbar integration, quick switching (Alt+Tab), and focused workflow.
            </div>
        </div>
        """
        st.markdown(glass_card(desktop_html), unsafe_allow_html=True)

    # 2. Copy App Link Box & Actions
    try:
        query_params = getattr(st, "query_params", {})
        is_embedded = query_params.get("embed") in ("true", True, ["true"]) or query_params.get("source") == "pwa"
    except Exception:
        is_embedded = False

    col_act1, col_act2 = st.columns([1.5, 1] if not in_dialog else [1, 1], gap="small")
    with col_act1:
        st.markdown(
            '<div class="rl-tile-title" style="color: var(--text); margin: 0.6rem 0 0.2rem 0;">📋 Copy app link</div>',
            unsafe_allow_html=True,
        )
        st.code(raw_app_url, language="text")

    with col_act2:
        st.markdown(
            '<div class="rl-tile-title" style="color: var(--text); margin: 0.6rem 0 0.2rem 0;">🚀 Direct Launch</div>',
            unsafe_allow_html=True,
        )
        if is_embedded or running_app:
            st.markdown(
                '<div style="font-size: 0.82rem; color: var(--pos); font-weight: 600; margin-bottom: 0.35rem;">'
                '✅ You are already in the installed app!'
                '</div>',
                unsafe_allow_html=True,
            )
            if is_demo_mode_enabled():
                if st.button("⚡ Enter Demo Mode", key="btn_dlg_demo_mode", type="primary", use_container_width=True):
                    from modules.auth import login_as_guest
                    login_as_guest()
                    st.rerun()
        else:
            st.link_button(
                "Open installable version",
                pwa_shell_url,
                use_container_width=True,
                type="primary",
            )

    # 3. QR Code Generator (silently skipped if qrcode not installed)
    try:
        import qrcode
        import io

        qr = qrcode.QRCode(
            version=1,
            box_size=4 if in_dialog else 5,
            border=2,
        )
        qr.add_data(pwa_shell_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#FFFFFF", back_color="#0E0B1F")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        st.image(buf.getvalue(), caption="Scan to open on phone", width=140 if in_dialog else 170)
    except Exception:
        pass

    # 4. Good to know note (hidden inside installed app shell)
    if not running_app:
        note_html = """
        <div style="font-size: 0.84rem; color: var(--muted); margin-top: 0.75rem; line-height: 1.6; background: rgba(155, 92, 255, 0.08); padding: 0.65rem 0.85rem; border-radius: 8px; border: 1px solid rgba(155, 92, 255, 0.2);">
            💡 <strong>Already viewing in your browser?</strong> You do not need to download a file. To install on your home screen or desktop:
            <br>• <strong>Android</strong>: Tap Chrome menu (<strong>⋮</strong>) ➔ <strong>"Install app"</strong>.
            <br>• <strong>iPhone</strong>: In Safari, tap Share (<strong>⎋</strong>) ➔ <strong>"Add to Home Screen"</strong>.
            <br>• <strong>Laptop/Desktop</strong>: Click the <strong>Install</strong> icon in Chrome/Edge URL bar.
            <br>• <strong>To start right away</strong>: Close this dialog and tap <strong>Continue as Guest</strong> (or <strong>Try as guest →</strong>) on the login card!
        </div>
        """
        st.markdown(note_html, unsafe_allow_html=True)


if hasattr(st, "dialog"):
    @st.dialog("Install ReviewLens App")
    def show_install_dialog(app_url: str = "", pwa_shell_url: Optional[str] = None) -> None:
        """Modal dialog displaying the shared ReviewLens install guide."""
        render_install_content(app_url=app_url, pwa_shell_url=pwa_shell_url, in_dialog=True)
else:
    def show_install_dialog(app_url: str = "", pwa_shell_url: Optional[str] = None) -> None:
        """Fallback when st.dialog is not available."""
        with st.expander("📲 Install ReviewLens App", expanded=True):
            render_install_content(app_url=app_url, pwa_shell_url=pwa_shell_url, in_dialog=True)


def render_install_page(app_url: str, pwa_shell_url: Optional[str] = None) -> None:
    """
    Renders the dedicated Install App view for ReviewLens:
    - Title and introductory value proposition
    - Quick KPI tiles (footprint, cross-platform, PWA status)
    - Reusable tabbed installation guides and launch actions
    """
    raw_app_url = str(app_url or "").strip()
    if not raw_app_url:
        raw_app_url = get_app_url()

    if pwa_shell_url is None:
        pwa_shell_url = get_pwa_shell_url()

    # 1. HERO TITLE & VALUE PROPOSITION
    hero_html = """
    <div style="margin-bottom: 0.2rem;">
        <div class="rl-tile-title" style="color: var(--accent);">📲 PROGRESSIVE WEB APPLICATION (PWA)</div>
        <h1 style="font-size: 2.1rem; font-weight: 800; color: var(--text); margin: 0 0 0.5rem 0; letter-spacing: -0.025em;">Install ReviewLens</h1>
        <p style="color: var(--text); font-size: 1.05rem; margin: 0; line-height: 1.55;">
            Use ReviewLens like a normal app on your phone or computer. No app store needed.
        </p>
    </div>
    """
    st.markdown(glass_card(hero_html), unsafe_allow_html=True)

    # 2. KPI TILES (FOOTPRINT, COMPATIBILITY, ARCHITECTURE)
    kc1, kc2, kc3 = st.columns(3)
    with kc1:
        st.markdown(
            kpi_tile(
                label="App Store Footprint",
                value="0 MB",
                delta="No Download",
                tone="pos",
                sublabel="Direct web installation",
            ),
            unsafe_allow_html=True,
        )
    with kc2:
        st.markdown(
            kpi_tile(
                label="Supported Platforms",
                value="3 Systems",
                delta="Cross-Device",
                tone="pos",
                sublabel="Android • iOS • Desktop",
            ),
            unsafe_allow_html=True,
        )
    with kc3:
        st.markdown(
            kpi_tile(
                label="PWA Engine",
                value="PWA Ready",
                delta="Service Worker",
                tone="mixed",
                sublabel="Standalone window mode",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)

    # 3. SHARED INSTALL CONTENT
    render_install_content(app_url=raw_app_url, pwa_shell_url=pwa_shell_url, in_dialog=False)
