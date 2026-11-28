"""
ReviewLens Navigation & Header Component.
Provides unified dark purple top bar with branding, user identity,
comparison tray indicator, and standalone app download trigger.
"""

from typing import Optional, Dict, Any
import streamlit as st

from components.top_bar import render_top_bar, get_top_bar_html


def render_header(
    compare_count: int = 0,
    active_nav: str = "Catalogue",
    user: Optional[Dict[str, Any]] = None,
    *args,
    **kwargs
) -> None:
    """
    Renders the modern dark purple header with branding, comparison tray indicator,
    and download app action.
    """
    if user is None:
        user = kwargs.get("user") or st.session_state.get("user_profile")

    render_top_bar(
        is_authenticated=True,
        user=user,
        compare_count=compare_count
    )
