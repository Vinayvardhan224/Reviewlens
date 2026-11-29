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

