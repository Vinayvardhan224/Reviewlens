"""
ReviewLens Application Configuration.
Canonical source of truth for the deployment target URL.
"""

from modules.secrets_util import get_secret

DEFAULT_APP_URL = "https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app"
DEFAULT_PWA_URL = "https://vinayvardhan224.github.io/Reviewlens/"
DEFAULT_APK_URL = "https://github.com/Vinayvardhan224/Reviewlens/releases/latest/download/ReviewLens.apk"


def get_app_url() -> str:
    """
    Returns the canonical application URL.
    Checks secret 'APP_URL' first. If set, non-empty, and uses HTTPS, returns it.
    Otherwise returns DEFAULT_APP_URL.
    """
    configured = (get_secret("APP_URL") or "").strip()
    if configured and configured.startswith("https://"):
        return configured
    return DEFAULT_APP_URL


def get_pwa_url() -> str:
    """
    Returns the canonical Progressive Web App (PWA) shell URL hosted on GitHub Pages.
    Checks secrets 'PWA_URL', 'REVIEWLENS_PWA_URL', or 'REVIEWLENS_INSTALL_URL'.
    If set, non-empty, and uses HTTPS, returns it.
    Otherwise returns DEFAULT_PWA_URL.
    """
    configured = (
        get_secret("PWA_URL")
        or get_secret("REVIEWLENS_PWA_URL")
        or get_secret("REVIEWLENS_INSTALL_URL")
        or ""
    ).strip()
    if configured and configured.startswith("https://"):
        return configured
    return DEFAULT_PWA_URL


def get_apk_url() -> str:
    """
    Returns the canonical Android APK download URL.
    Checks secret 'APK_URL' first. If set, non-empty, and uses HTTPS, returns it.
    Otherwise returns DEFAULT_APK_URL.
    """
    configured = (get_secret("APK_URL") or "").strip()
    if configured and configured.startswith("https://"):
        return configured
    return DEFAULT_APK_URL


def is_running_as_app() -> bool:
    """
    Returns True when loaded from the installed PWA or Android wrapper (?app=1).
    Persists running_as_app in st.session_state so the flag survives reruns.
    """
    try:
        import streamlit as st

        qp_val = False
        qp = getattr(st, "query_params", None)
        if qp is not None:
            raw = qp.get("app")
            if isinstance(raw, (list, tuple)):
                raw = raw[0] if raw else None
            if raw is not None and str(raw).strip().lower() in ("1", "true", "yes"):
                qp_val = True

        ss = getattr(st, "session_state", None)
        if ss is not None:
            if qp_val:
                ss["running_as_app"] = True
                return True
            if "running_as_app" in ss:
                return bool(ss["running_as_app"])
            ss["running_as_app"] = False
        return qp_val
    except Exception:
        return False

