"""
ReviewLens Application Configuration.
Canonical source of truth for the deployment target URL.
"""

from modules.secrets_util import get_secret

DEFAULT_APP_URL = "https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app"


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
