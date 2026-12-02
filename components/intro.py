"""
ReviewLens Opening Visual Intro Animation Component.
Provides a lightweight, pure CSS opening animation overlay shown once per session
to new/logged-out visitors, adhering to the ReviewLens dark purple design system.
"""

import time
import streamlit as st
from components.theme import THEME_TOKENS

INTRO_DURATION_SECONDS = 3.2


def _now() -> float:
    """Isolated wall-clock helper for testability without perturbing stdlib logging timers."""
    return time.time()


# Compact CSS strictly under 6 KB
_INTRO_CSS = f"""
<style>
#rl-intro-overlay {{
position:fixed;top:0;left:0;width:100vw;height:100vh;height:100dvh;z-index:999999;
background:{THEME_TOKENS.get("--bg", "#0E0B1F")};
background-image:radial-gradient(rgba(255,255,255,0.04) 1px,transparent 1px),radial-gradient(900px 500px at 50% -8%,rgba(155,92,255,0.28),transparent 70%),radial-gradient(700px 420px at 90% 105%,rgba(34,211,238,0.12),transparent 70%);
background-size:24px 24px,100% 100%,100% 100%;
display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden;box-sizing:border-box;
padding:env(safe-area-inset-top,16px) env(safe-area-inset-right,16px) env(safe-area-inset-bottom,16px) env(safe-area-inset-left,16px);
opacity:0;visibility:hidden;pointer-events:none;
}}
.rl-intro-stage {{
display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;
max-width:min(92vw,560px);padding:1.5rem;box-sizing:border-box;user-select:none;
}}
.rl-intro-logo {{ width:110px;height:110px;filter:drop-shadow(0 14px 40px rgba(155,92,255,0.45)); }}
.rl-intro-wordmark {{
font-family:'Inter',-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
font-size:clamp(2rem,6.5vw,3.2rem);font-weight:800;letter-spacing:-0.03em;
color:{THEME_TOKENS.get("--text", "#F5F4FF")};margin-top:1.2rem;line-height:1.1;
}}
.rl-intro-gradient {{
background:linear-gradient(135deg,{THEME_TOKENS.get("--accent", "#9B5CFF")} 0%,{THEME_TOKENS.get("--cyan", "#22D3EE")} 100%);
-webkit-background-clip:text;-webkit-text-fill-color:transparent;
}}
.rl-intro-tagline {{
font-family:'Inter',-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
font-size:clamp(0.85rem,2.8vw,1.05rem);color:{THEME_TOKENS.get("--muted", "#B4B0CC")};
margin-top:0.65rem;line-height:1.45;max-width:min(90vw,440px);
}}
.rl-intro-progress {{ position:absolute;bottom:0;left:0;width:100%;height:3px;background:rgba(255,255,255,0.06); }}
.rl-intro-progress-bar {{ height:100%;width:100%;background:linear-gradient(90deg,{THEME_TOKENS.get("--accent", "#9B5CFF")} 0%,{THEME_TOKENS.get("--accent-2", "#7138F5")} 50%,{THEME_TOKENS.get("--cyan", "#22D3EE")} 100%); }}
.rl-intro-skip-toggle {{ position:absolute;opacity:0;pointer-events:none;width:0;height:0; }}
.rl-intro-skip-btn {{
position:absolute;bottom:calc(1.2rem + env(safe-area-inset-bottom,0px));right:calc(1.2rem + env(safe-area-inset-right,0px));
color:rgba(245,244,255,0.65);font-size:0.82rem;font-weight:500;cursor:pointer;padding:0.35rem 0.85rem;border-radius:999px;
background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.12);backdrop-filter:blur(8px);user-select:none;z-index:10;
}}
#rl-intro-overlay:has(#rl-intro-skip-toggle:checked) {{ display:none!important;opacity:0!important;visibility:hidden!important;pointer-events:none!important;animation:none!important; }}
@media (max-width:640px) {{ .rl-intro-logo {{ width:96px;height:96px; }} .rl-intro-stage {{ padding:1rem; }} }}
@media (prefers-reduced-motion:no-preference) {{
#rl-intro-overlay {{ visibility:visible;opacity:1;pointer-events:auto;animation:rlOverlayExit 0.5s ease-in-out 2.4s forwards;animation-fill-mode:forwards; }}
.rl-intro-logo {{ animation:rlLogoAppear 0.4s ease-out forwards; }}
.rl-intro-ring {{ stroke-dasharray:742;stroke-dashoffset:742;animation:rlRingDraw 0.6s cubic-bezier(0.4,0,0.2,1) 0.1s forwards; }}
.rl-intro-star {{ transform-origin:226px 226px;transform:scale(0);opacity:0;animation:rlStarScale 0.4s cubic-bezier(0.175,0.885,0.32,1.275) 0.5s forwards; }}
.rl-intro-handle {{ stroke-dasharray:125;stroke-dashoffset:125;animation:rlHandleSlide 0.3s ease-out 0.8s forwards; }}
.rl-intro-wordmark {{ opacity:0;transform:translateY(16px);animation:rlWordmarkRise 0.5s cubic-bezier(0.16,1,0.3,1) 0.9s forwards; }}
.rl-intro-tagline {{ opacity:0;transform:translateY(10px);animation:rlTaglineFade 0.4s ease-out 1.3s forwards; }}
.rl-intro-progress-bar {{ width:0%;animation:rlProgressFill 2.4s cubic-bezier(0.4,0,0.2,1) forwards; }}
}}
@media (prefers-reduced-motion:reduce) {{
#rl-intro-overlay {{ animation:rlCalmFade 1.4s ease-in-out forwards;animation-fill-mode:forwards; }}
.rl-intro-logo,.rl-intro-wordmark,.rl-intro-tagline,.rl-intro-star {{ opacity:1;transform:none;animation:none; }}
.rl-intro-ring,.rl-intro-handle {{ stroke-dashoffset:0;animation:none; }}
.rl-intro-progress-bar {{ width:100%;animation:none; }}
}}
@keyframes rlLogoAppear {{ 0% {{ opacity:0;transform:scale(0.85); }} 100% {{ opacity:1;transform:scale(1); }} }}
@keyframes rlRingDraw {{ 0% {{ stroke-dashoffset:742; }} 100% {{ stroke-dashoffset:0; }} }}
@keyframes rlStarScale {{ 0% {{ transform:scale(0);opacity:0; }} 70% {{ transform:scale(1.16);opacity:1; }} 100% {{ transform:scale(1);opacity:1; }} }}
@keyframes rlHandleSlide {{ 0% {{ stroke-dashoffset:125; }} 100% {{ stroke-dashoffset:0; }} }}
@keyframes rlWordmarkRise {{ 0% {{ opacity:0;transform:translateY(16px); }} 100% {{ opacity:1;transform:translateY(0); }} }}
@keyframes rlTaglineFade {{ 0% {{ opacity:0;transform:translateY(10px); }} 100% {{ opacity:0.9;transform:translateY(0); }} }}
@keyframes rlProgressFill {{ 0% {{ width:0%; }} 100% {{ width:100%; }} }}
@keyframes rlOverlayExit {{ 0% {{ opacity:1;transform:translateY(0);visibility:visible;pointer-events:auto; }} 99% {{ opacity:0;transform:translateY(-24px);visibility:visible;pointer-events:none; }} 100% {{ opacity:0;transform:translateY(-30px);visibility:hidden;pointer-events:none; }} }}
@keyframes rlCalmFade {{ 0% {{ opacity:0;visibility:visible;pointer-events:auto; }} 18% {{ opacity:1;visibility:visible;pointer-events:auto; }} 78% {{ opacity:1;visibility:visible;pointer-events:auto; }} 100% {{ opacity:0;visibility:hidden;pointer-events:none; }} }}
</style>
"""


def get_intro_html() -> str:
    """Generates the deterministic HTML/SVG/CSS payload for the opening intro animation."""
    return f"""{_INTRO_CSS}
<div id="rl-intro-overlay" class="rl-intro-overlay" aria-hidden="true" role="presentation">
<input type="checkbox" id="rl-intro-skip-toggle" class="rl-intro-skip-toggle" aria-label="Skip intro animation" />
<div class="rl-intro-stage">
<svg class="rl-intro-logo" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="110" height="110" aria-hidden="true" role="img">
<defs>
<linearGradient id="rl-intro-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#8B4DFF"/><stop offset="100%" stop-color="#5B24D6"/></linearGradient>
<linearGradient id="rl-intro-star" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#FFFFFF"/><stop offset="100%" stop-color="#E4D7FF"/></linearGradient>
<radialGradient id="rl-intro-glow" cx="0.3" cy="0.2" r="0.9"><stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.28"/><stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/></radialGradient>
</defs>
<rect width="512" height="512" rx="112" fill="url(#rl-intro-bg)"/>
<rect width="512" height="512" rx="112" fill="url(#rl-intro-glow)"/>
<circle class="rl-intro-ring" cx="226" cy="226" r="118" fill="rgba(255,255,255,0.10)" stroke="#FFFFFF" stroke-width="26"/>
<line class="rl-intro-handle" x1="316" y1="316" x2="402" y2="402" stroke="#22D3EE" stroke-width="34" stroke-linecap="round"/>
<path class="rl-intro-star" fill="url(#rl-intro-star)" d="M226 150 l20.5 41.6 45.9 6.7 -33.2 32.4 7.8 45.7 -41-21.6 -41 21.6 7.8-45.7 -33.2-32.4 45.9-6.7z"/>
</svg>
<div class="rl-intro-wordmark">Review<span class="rl-intro-gradient">Lens</span></div>
<div class="rl-intro-tagline">Understand every review. Decide with evidence.</div>
</div>
<label for="rl-intro-skip-toggle" class="rl-intro-skip-btn">Skip &rsaquo;</label>
<div class="rl-intro-progress"><div class="rl-intro-progress-bar"></div></div>
</div>
"""


def is_reduce_effects_active() -> bool:
    """Returns True if the user has enabled reduce effects in session state."""
    return bool(
        st.session_state.get("rl_reduce_effects", False)
        or st.session_state.get("chk_reduce_effects", False)
    )


def render_intro() -> None:
    """
    Renders the opening intro animation deterministically across Streamlit reruns
    for the first INTRO_DURATION_SECONDS (3.2 s) of a session so reruns do not cut
    off the intro early, then stops emitting it and marks intro_done=True.
    Skipped completely when reduce effects toggle is active.
    """
    if st.session_state.get("intro_done"):
        return

    if is_reduce_effects_active():
        st.session_state["intro_done"] = True
        return

    now = _now()
    started_at = st.session_state.get("intro_started_at")
    if started_at is None:
        started_at = now
        st.session_state["intro_started_at"] = started_at

    if (now - float(started_at)) < INTRO_DURATION_SECONDS:
        intro_markup = get_intro_html()
        # Inject stylesheet via st.html when available so Streamlit Markdown sanitization never strips <style>
        if hasattr(st, "html"):
            try:
                st.html(_INTRO_CSS)
            except Exception:
                pass
        st.markdown(intro_markup, unsafe_allow_html=True)
    else:
        st.session_state["intro_done"] = True
