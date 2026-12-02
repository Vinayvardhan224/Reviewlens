"""
Error Boundary Helper for ReviewLens Views.
Wraps view rendering in `safe_render(view_name, fn)` so unexpected runtime
exceptions never expose raw tracebacks (unless REVIEWLENS_DEBUG=1), while
letting Streamlit control-flow exceptions (st.stop, st.rerun, st.switch_page)
propagate normally.
"""

import html
import logging
import os
import traceback
from typing import Callable, Optional

import streamlit as st

_LOGGER = logging.getLogger("reviewlens.error_boundary")


def _is_streamlit_control_exception(exc: BaseException) -> bool:
    """Return True if `exc` is a Streamlit flow-control exception (stop/rerun/switch_page)."""
    for cls in type(exc).__mro__:
        if cls.__name__ in ("StopException", "RerunException", "SwitchPageException", "ControlException"):
            return True
        mod = getattr(cls, "__module__", "")
        if mod.startswith("streamlit.runtime.scriptrunner") and cls.__name__.endswith("Exception"):
            return True
    return False


def safe_render(
    view_name: str,
    fn: Callable[[], None],
    on_go_home: Optional[Callable[[], None]] = None,
) -> None:
    """
    Execute view render callable `fn()` inside an error boundary.
    - Re-raises Streamlit control-flow exceptions (stop/rerun/switch_page).
    - Logs unexpected exceptions safely via `logging` (no user/secret fields).
    - Displays friendly error card with 'Try again' and 'Go to Home' buttons.
    - Shows traceback details only when REVIEWLENS_DEBUG=1.
    """
    try:
        fn()
    except BaseException as exc:
        if _is_streamlit_control_exception(exc):
            raise
        if not isinstance(exc, Exception):
            raise

        safe_view = str(view_name or "view")
        _LOGGER.exception("Unhandled exception while rendering view '%s': %s", safe_view, type(exc).__name__)

        esc_view = html.escape(safe_view)
        st.markdown(
            '<div class="rl-glass" style="border-left: 3px solid var(--neg); padding: 20px 24px;">'
            '<div style="font-size: 16px; font-weight: 700; color: var(--text); margin-bottom: 0.35rem;">'
            'Something went wrong on this page'
            '</div>'
            f'<div style="font-size: 13.5px; color: var(--muted);">'
            f'ReviewLens ran into an unexpected problem while rendering <b>{esc_view}</b>. '
            'Your session and saved data remain intact.'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        col_try, col_home, _ = st.columns([1.2, 1.3, 3.0])
        with col_try:
            if st.button("Try again", key="err_boundary_try_again", type="primary", use_container_width=True):
                st.rerun()
        with col_home:
            if st.button("Go to Home", key="err_boundary_go_home", use_container_width=True):
                if on_go_home:
                    on_go_home()
                else:
                    st.session_state["nav_view"] = "🏠 Home / Discovery"
                    st.session_state["pending_nav"] = "🏠 Home / Discovery"
                    st.rerun()

        if os.getenv("REVIEWLENS_DEBUG", "").strip() == "1":
            with st.expander("Debug Traceback (REVIEWLENS_DEBUG=1)", expanded=False):
                st.code(traceback.format_exc(), language="text")
