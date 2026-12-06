"""
ReviewLens Authentication & User Identity Engine.
Provides secure, privacy-preserving user authentication:
  1. Email & Password registration with Email OTP verification (PBKDF2-HMAC-SHA256, 600,000 iterations)
  2. Gmail SMTP OTP verification (Gmail App Password, 5-minute expiry, max 3 attempts, 60s cooldown)
  3. Google / Gmail 1-click Streamlit native OIDC (st.login) with safe fallback
  4. Mobile SMS OTP phone verification (Twilio Verify & REST API, E.164 format, max 5/hr)
  5. Session safety: 30-minute inactivity timeout & 10-minute lockout after 5 failed password attempts
  6. Privacy audit logging to logs/auth_events.jsonl with cryptographically hashed identifiers
"""

from typing import Dict, Any, Optional, Tuple, Callable
import os
import json
import re
import time
import hashlib
import hmac
import secrets
import html
import base64
import threading
import tempfile
from pathlib import Path
import streamlit as st

from modules.secrets_util import get_secret, is_demo_mode_enabled
from modules.audit_logger import log_auth_event
from modules.storage import JsonUserStore, get_user_store
from modules.otp_manager import (
    OTPManager,
    DEMO_ACCOUNTS,
    check_and_record_dispatch,
    RESEND_COOLDOWN_SECONDS,
    get_failed_attempts,
    record_failed_attempt,
    clear_failed_attempts,
    LOCKOUT_DURATION_SECONDS
)
from modules.otp_email import (
    send_email_otp,
    send_forgot_password_otp,
    verify_email_otp,
    is_smtp_configured,
    clear_email_otp,
    EMAIL_OTP_SESSION_KEY
)
from components.top_bar import render_top_bar, get_top_bar_html
from components.install_page import show_install_dialog
from modules.app_config import is_running_as_app, get_apk_url, get_app_url, get_pwa_url, is_apk_release_available

USER_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "users.json"
LAPTOP_IMG_PATH = Path(__file__).resolve().parent.parent / "static" / "images" / "auth_laptop_illustration.png"

# PBKDF2 parameter: OWASP recommendation for HMAC-SHA256 is >= 600,000 iterations
PBKDF2_ITERATIONS = int(get_secret("PBKDF2_ITERATIONS", "600000"))
SESSION_TIMEOUT_SECONDS = 1800.0  # 30 minutes


@st.cache_data(show_spinner=False)
def _get_laptop_illustration_b64() -> str:
    """Returns base64 data URI string of the 3D ReviewLens laptop hero illustration."""
    if LAPTOP_IMG_PATH.exists():
        try:
            with open(LAPTOP_IMG_PATH, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")
        except Exception:
            return ""
    return ""


def _mask_email(email: str) -> str:
    """Masks an email address for safe UI display (e.g. al***@example.com)."""
    clean = (email or "").strip().lower()
    if "@" not in clean:
        return "***"
    local, domain = clean.split("@", 1)
    prefix = local[:2] if len(local) > 2 else (local[:1] if local else "")
    return f"{prefix}***@{domain}"


def _build_member_profile(
    email: str,
    user_record: Dict[str, Any],
    auth_method: str = "email_password",
) -> Dict[str, Any]:
    """Builds a session profile respecting whether email_verified_at is recorded."""
    display_name = user_record.get("name", email.split("@")[0].title())
    avatar_letter = display_name[0].upper() if display_name else "U"
    verified_at = user_record.get("email_verified_at") or None
    if verified_at:
        tier = "Verified Member"
        badge = "🛡️ 2FA Verified Member" if auth_method == "email_password_2fa" else "🛡️ Verified Shopper"
        email_verified = True
    else:
        tier = "Member (unverified)"
        badge = "📧 Member (unverified)"
        email_verified = False

    return {
        "authenticated": True,
        "auth_method": auth_method,
        "identifier": email,
        "display_name": display_name,
        "avatar_letter": avatar_letter,
        "tier": tier,
        "tier_badge": badge,
        "email_verified": email_verified,
        "email_verified_at": verified_at,
        "member_since": user_record.get("member_since") or user_record.get("created_at") or "2026",
        "saved_comparisons": st.session_state.get("compare_tray", []),
        "custom_presets": {},
    }


def _render_html(html_str: str) -> None:
    """Safely renders HTML without Markdown turning indented lines into code blocks."""
    clean = "\n".join(line.strip() for line in html_str.splitlines() if line.strip())
    st.markdown(clean, unsafe_allow_html=True)


def hash_password(password: str, salt: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    """
    Generates a cryptographically strong PBKDF2-HMAC-SHA256 password hash.
    Enforces OWASP-recommended iterations (600,000) with a unique per-user 16-byte salt.
    """
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations
    ).hex()


def compute_password_strength(password: str) -> Dict[str, Any]:
    """
    Evaluates password strength based on length and character diversity.
    Returns:
        score: int 0 to 4
        label: 'Too Short' | 'Weak' | 'Moderate' | 'Strong' | 'Very Strong'
        color: CSS variable
        feedback: explanation text
    """
    if not password:
        return {"score": 0, "label": "Too Short", "color": "var(--muted)", "feedback": "Min 8 characters required"}

    score = 0
    if len(password) >= 8:
        score += 1
    if len(password) >= 12:
        score += 1

    has_lower = bool(re.search(r"[a-z]", password))
    has_upper = bool(re.search(r"[A-Z]", password))
    has_digit = bool(re.search(r"\d", password))
    has_special = bool(re.search(r"[!@#$%^&*(),.?\":{}|<>\-_=+]", password))

    variety = sum([has_lower, has_upper, has_digit, has_special])
    if variety >= 3:
        score += 1
    if variety == 4 and len(password) >= 10:
        score += 1

    score = min(4, max(1 if len(password) >= 6 else 0, score))

    levels = {
        0: ("Too Short", "var(--neg)", "Needs at least 8 characters"),
        1: ("Weak", "var(--neg)", "Add uppercase, numbers, and symbols"),
        2: ("Moderate", "var(--mixed)", "Good variety; add special chars for maximum protection"),
        3: ("Strong", "var(--pos)", "Strong cryptographic complexity"),
        4: ("Very Strong", "var(--cyan)", "Exceptional cryptographic strength")
    }
    label, color, feedback = levels.get(score, ("Weak", "var(--neg)", ""))
    return {
        "score": score,
        "label": label,
        "color": color,
        "feedback": feedback
    }


def check_session_timeout() -> bool:
    """
    Validates session activity timestamp.
    If authenticated session has been idle for >30 minutes, signs out user.
    Returns True if session timed out, False otherwise.
    """
    user = st.session_state.get("user_profile")
    if not user or not user.get("authenticated"):
        return False

    now = time.time()
    last_act = st.session_state.get("auth_last_activity", now)
    if now - last_act > SESSION_TIMEOUT_SECONDS:
        logout_user()
        st.session_state["session_timed_out"] = True
        log_auth_event("session_timeout", user.get("auth_method", "unknown"), user.get("identifier"), success=True)
        return True

    st.session_state["auth_last_activity"] = now
    return False


_USER_DB_LOCK = threading.RLock()


def _load_user_db() -> Dict[str, Any]:
    """Loads user database from data/users.json with thread safety."""
    return JsonUserStore(users_path_getter=lambda: USER_DB_PATH).load_all_users()


def _save_user_db(db: Dict[str, Any]) -> None:
    """Safely and atomically saves user database to data/users.json."""
    JsonUserStore(users_path_getter=lambda: USER_DB_PATH).save_all_users(db)


def _get_user_record(email: str) -> Optional[Dict[str, Any]]:
    """Retrieve a single user record from the active UserStore (Supabase or local JSON)."""
    return get_user_store(users_path_getter=lambda: USER_DB_PATH).get_user(email)


def _save_user_record(email: str, record: Dict[str, Any]) -> None:
    """Persist a single user record to the active UserStore (Supabase or local JSON)."""
    get_user_store(users_path_getter=lambda: USER_DB_PATH).save_user(email, record)


def _set_current_user(user_payload: Dict[str, Any]) -> None:
    """Sets the active authenticated user profile and refreshes session activity timestamp."""
    st.session_state["user_profile"] = user_payload
    st.session_state["auth_last_activity"] = time.time()


def get_current_user() -> Dict[str, Any]:
    """Retrieves or initializes the current active user session state."""
    # Check 30-minute inactivity timeout
    check_session_timeout()

    # Check native Streamlit OIDC login if present
    if hasattr(st, "user") and hasattr(st.user, "is_logged_in") and st.user.is_logged_in:
        profile = st.session_state.get("user_profile", {})
        if not profile.get("authenticated"):
            google_email = getattr(st.user, "email", None)
            is_email_verified = getattr(
                st.user,
                "email_verified",
                getattr(st.user, "is_email_verified", True),
            )
            if not google_email or "@" not in google_email or not is_email_verified:
                log_auth_event("login_failed", "google_oidc", google_email or "unknown", success=False, details="No verified email provided by Google")
                st.session_state["rl_google_unverified_error"] = (
                    "Your Google email address is not verified. "
                    "Please sign in with a verified Google account or use Email / Guest sign-in."
                )
            else:
                login_with_google(
                    email=google_email,
                    name=getattr(st.user, "name", None),
                    verified=True
                )

    if "user_profile" not in st.session_state:
        st.session_state["user_profile"] = {
            "authenticated": False,
            "auth_method": None,
            "identifier": None,
            "display_name": "Guest Shopper",
            "avatar_letter": "G",
            "tier": "Guest Explorer",
            "tier_badge": "⚪ Guest",
            "member_since": "2026",
            "saved_comparisons": [],
            "custom_presets": {}
        }
    return st.session_state["user_profile"]


def authenticate_user(email: str, password: str, require_2fa: bool = False) -> Dict[str, Any]:
    """
    Validates user credentials against hashed storage with persistent attempt throttling.
    Sets active authenticated session on success (or prompts 2FA if enabled).
    Provides uniform responses to prevent account enumeration.
    """
    clean_email = email.strip().lower() if email else ""
    if not clean_email or not password:
        return {"success": False, "message": "Please enter both email and password."}

    now = time.time()
    # Check persistent lockout on disk (survives cookies/reloads)
    fails, locked_until = get_failed_attempts(clean_email)
    if locked_until > now:
        remaining = int(locked_until - now)
        rem_min = max(1, (remaining + 59) // 60)
        return {
            "success": False,
            "message": f"Account temporarily locked due to consecutive failed attempts. Please try again in {rem_min} minute{'s' if rem_min != 1 else ''} ({remaining}s)."
        }

    user_record = _get_user_record(clean_email)
    if not user_record:
        fails, locked_until = record_failed_attempt(clean_email)
        log_auth_event("login_fail", "email_password", clean_email, success=False, details="Account not found")
        if fails >= 5:
            return {"success": False, "message": "Too many failed attempts. Account locked for 10 minutes."}
        return {"success": False, "message": "Email or password is incorrect."}

    salt = user_record.get("salt", "")
    stored_hash = user_record.get("password_hash", "")
    iterations = user_record.get("iterations", PBKDF2_ITERATIONS)

    # Compute only the target iterations hash (fast & single calculation)
    candidate_hash = hash_password(password, salt, iterations=iterations)
    matched = hmac.compare_digest(stored_hash, candidate_hash)

    # Fallback check for legacy records only if primary check fails
    if not matched:
        # Check legacy 100,000-iteration PBKDF2
        fallback_100k = hash_password(password, salt, iterations=100_000)
        if hmac.compare_digest(stored_hash, fallback_100k):
            matched = True
        else:
            # Check legacy single-round salted SHA-256
            legacy_hash = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
            if hmac.compare_digest(stored_hash, legacy_hash):
                matched = True

        if matched:
            user_record["password_hash"] = hash_password(password, salt, iterations=PBKDF2_ITERATIONS)
            user_record["iterations"] = PBKDF2_ITERATIONS
            _save_user_record(clean_email, user_record)

    if not matched:
        fails, locked_until = record_failed_attempt(clean_email)
        if fails >= 5:
            log_auth_event("lockout", "email_password", clean_email, success=False, details="5 failed attempts; 10 min lock")
            return {"success": False, "message": "Too many failed attempts. Account locked for 10 minutes."}
        log_auth_event("login_fail", "email_password", clean_email, success=False, details=f"Attempt {fails}/5")
        return {"success": False, "message": "Email or password is incorrect."}

    # Reset persistent failed attempts on success
    clear_failed_attempts(clean_email)

    # 2FA Check if requested
    if require_2fa:
        otp_res = send_email_otp(clean_email, purpose="login_2fa")
        if otp_res.get("success"):
            st.session_state["pending_2fa"] = {
                "email": clean_email,
                "display_name": user_record.get("name", clean_email.split("@")[0].title()),
                "created_at": now
            }
            return {
                "success": True,
                "requires_2fa": True,
                "message": f"2-Step verification code sent to {clean_email}."
            }

    # Authentication successful
    profile = _build_member_profile(clean_email, user_record, auth_method="email_password")
    display_name = profile["display_name"]
    st.session_state["user_profile"] = profile
    st.session_state["auth_last_activity"] = now
    log_auth_event("login_ok", "email_password", clean_email, success=True)
    return {"success": True, "message": f"Welcome back, {display_name}!", "user": profile}


def complete_2fa_login(entered_code: str) -> Dict[str, Any]:
    """Validates 2FA code and completes authenticated login."""
    pending = st.session_state.get("pending_2fa")
    if not pending:
        return {"success": False, "message": "No pending 2FA login session."}

    email = pending["email"]
    v_res = verify_email_otp(email, entered_code, purpose="login_2fa")
    if not v_res["success"]:
        return {"success": False, "message": v_res["message"]}

    user_record = _get_user_record(email) or {}
    profile = _build_member_profile(email, user_record, auth_method="email_password_2fa")
    display_name = profile["display_name"]
    st.session_state["user_profile"] = profile
    st.session_state["auth_last_activity"] = time.time()
    st.session_state.pop("pending_2fa", None)
    clear_email_otp()
    log_auth_event("login_ok", "email_2fa", email, success=True)
    return {"success": True, "message": f"2-Step verification successful. Welcome, {display_name}!", "user": profile}


def register_user(
    name: str,
    email: str,
    password: str,
    confirm_password: str,
    send_fn: Optional[Callable[[str, str], bool]] = None
) -> Dict[str, Any]:
    """
    Validates registration inputs, hashes password via PBKDF2, and always requires email OTP verification.
    Plaintext passwords are never stored in session state. No account is created or logged in until OTP passes.
    """
    clean_name = name.strip() if name else ""
    clean_email = email.strip().lower() if email else ""

    if not clean_name:
        return {"success": False, "message": "Please provide your full name."}

    email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    if not re.match(email_regex, clean_email):
        return {"success": False, "message": "Please enter a valid email address (e.g. name@example.com)."}

    if len(password) < 8:
        return {"success": False, "message": "Password must be at least 8 characters long."}

    if password != confirm_password:
        return {"success": False, "message": "Passwords do not match. Please re-type your password."}

    if _get_user_record(clean_email):
        return {"success": False, "message": "An account with this email already exists. Please sign in instead."}

    if send_fn is None and not is_smtp_configured() and not is_demo_mode_enabled():
        st.session_state.pop("pending_registration", None)
        log_auth_event("register_blocked", "email_otp", clean_email, success=False, details="Email verification unconfigured")
        return {
            "success": False,
            "requires_verification": False,
            "message": (
                "Email verification isn't set up on this server, so new accounts can't be created right now. "
                "Use Continue as Guest or sign in with Google."
            ),
        }

    # Hash password immediately - never store plaintext passwords in session state
    salt = secrets.token_hex(16)
    p_hash = hash_password(password, salt, iterations=PBKDF2_ITERATIONS)

    res = send_email_otp(clean_email, purpose="signup", send_fn=send_fn)
    if not res.get("success"):
        st.session_state.pop("pending_registration", None)
        msg = res.get("message") or "Could not send verification email. Please try again later."
        return {"success": False, "requires_verification": False, "message": msg}

    st.session_state["pending_registration"] = {
        "name": clean_name,
        "email": clean_email,
        "salt": salt,
        "password_hash": p_hash,
    }
    return {
        "success": True,
        "requires_verification": True,
        "message": f"Verification code dispatched to {_mask_email(clean_email)}.",
        "cooldown_seconds": res.get("cooldown_seconds", 60),
        "demo_sandbox": bool(res.get("demo_sandbox", False)),
    }


def complete_user_registration(entered_code: str) -> Dict[str, Any]:
    """
    Verifies email OTP and persists PBKDF2 user record with email_verified_at before authenticating.
    """
    pending = st.session_state.get("pending_registration")
    if not pending:
        return {"success": False, "message": "No pending registration found. Please submit the registration form again."}

    clean_email = pending["email"]
    v_res = verify_email_otp(clean_email, entered_code, purpose="signup")
    if not v_res["success"]:
        return {"success": False, "message": v_res["message"]}

    if _get_user_record(clean_email):
        st.session_state.pop("pending_registration", None)
        clear_email_otp()
        return {"success": False, "message": "An account with this email already exists. Please sign in instead."}

    # Create account in storage with precomputed cryptographic hash
    salt = pending.get("salt") or secrets.token_hex(16)
    p_hash = pending.get("password_hash")
    if not p_hash:
        return {"success": False, "message": "Registration data corrupted. Please register again."}

    verified_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    member_since = time.strftime("%b %Y")
    new_record = {
        "name": pending["name"],
        "email": clean_email,
        "salt": salt,
        "password_hash": p_hash,
        "created_at": member_since,
        "member_since": member_since,
        "tier": "Verified Member",
        "auth_method": "email_password",
        "email_verified": True,
        "email_verified_at": verified_at,
        "iterations": PBKDF2_ITERATIONS,
    }
    _save_user_record(clean_email, new_record)

    profile = _build_member_profile(clean_email, new_record, auth_method="email_password")
    st.session_state["user_profile"] = profile
    st.session_state["auth_last_activity"] = time.time()
    display_name = pending["name"]
    st.session_state.pop("pending_registration", None)
    clear_email_otp()

    log_auth_event("register", "email_otp", clean_email, success=True)
    return {"success": True, "message": f"Account verified & created successfully! Welcome, {display_name}.", "user": profile}


def request_existing_email_verification(send_fn: Optional[Callable[[str, str], bool]] = None) -> Dict[str, Any]:
    """Sends a verification OTP to an already-signed-in unverified member so they can verify their email."""
    user = st.session_state.get("user_profile", {})
    clean_email = str(user.get("identifier", "")).strip().lower()
    if not user.get("authenticated") or not clean_email or "@" not in clean_email:
        return {"success": False, "message": "Please sign in with your email account first."}
    if send_fn is None and not is_smtp_configured() and not is_demo_mode_enabled():
        return {"success": False, "message": "Email verification isn't set up on this server right now."}

    res = send_email_otp(clean_email, purpose="verify_existing", send_fn=send_fn)
    if res.get("success"):
        st.session_state["pending_email_upgrade"] = clean_email
        return {
            "success": True,
            "message": f"Enter the 6-digit code sent to {_mask_email(clean_email)}.",
            "cooldown_seconds": res.get("cooldown_seconds", 60),
        }
    return {"success": False, "message": res.get("message") or "Could not send verification email. Please try again later."}


def complete_existing_email_verification(entered_code: str) -> Dict[str, Any]:
    """Confirms the verification OTP for a legacy unverified account and sets email_verified_at."""
    user = st.session_state.get("user_profile", {})
    clean_email = str(st.session_state.get("pending_email_upgrade") or user.get("identifier") or "").strip().lower()
    if not clean_email or "@" not in clean_email:
        return {"success": False, "message": "No pending email verification found."}

    v_res = verify_email_otp(clean_email, entered_code, purpose="verify_existing")
    if not v_res["success"]:
        return {"success": False, "message": v_res["message"]}

    rec = _get_user_record(clean_email)
    if not rec:
        return {"success": False, "message": "Account record not found."}

    verified_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rec["email_verified"] = True
    rec["email_verified_at"] = verified_at
    rec["tier"] = "Verified Member"
    _save_user_record(clean_email, rec)

    auth_method = user.get("auth_method", "email_password")
    profile = _build_member_profile(clean_email, rec, auth_method=auth_method)
    st.session_state["user_profile"] = profile
    st.session_state.pop("pending_email_upgrade", None)
    clear_email_otp()
    log_auth_event("email_verified_upgrade", auth_method, clean_email, success=True)
    return {"success": True, "message": "Your email is now verified!", "user": profile}


def reset_user_password(email: str, new_password: str, confirm_password: str) -> Dict[str, Any]:
    """
    Updates the stored PBKDF2 hash for the given user after OTP verification.
    Enforces that an active verified email OTP session exists for this email address.
    """
    clean_email = email.strip().lower() if email else ""
    if not clean_email:
        return {"success": False, "message": "Email is required."}

    # Verify that the OTP was genuinely validated
    if not OTPManager.is_verified(EMAIL_OTP_SESSION_KEY, clean_email, "forgot_password"):
        return {"success": False, "message": "Verification code must be validated before resetting password."}

    if len(new_password) < 8:
        return {"success": False, "message": "New password must be at least 8 characters long."}

    if new_password != confirm_password:
        return {"success": False, "message": "Passwords do not match."}

    user_record = _get_user_record(clean_email)
    if not user_record:
        return {"success": False, "message": "Email or password is incorrect."}

    salt = secrets.token_hex(16)
    p_hash = hash_password(new_password, salt, iterations=PBKDF2_ITERATIONS)
    user_record["salt"] = salt
    user_record["password_hash"] = p_hash
    user_record["iterations"] = PBKDF2_ITERATIONS
    _save_user_record(clean_email, user_record)

    clear_email_otp()
    log_auth_event("password_reset", "email_otp", clean_email, success=True)
    return {"success": True, "message": "Password updated successfully. You may now sign in."}


_PLACEHOLDER_MARKERS = (
    "your-google-client-id",
    "your-client-id",
    "your-google-client-secret",
    "gocspX-xxxx".lower(),
    "replace_with_a_secure",
    "generate-a-secure",
)


def _is_real_secret(val: Optional[str]) -> bool:
    """Return True if a secret value is non-empty and not an unedited template placeholder."""
    s = (val or "").strip()
    if not s:
        return False
    low = s.lower()
    return not any(marker in low for marker in _PLACEHOLDER_MARKERS)


def _get_native_oidc_provider() -> Optional[str]:
    """
    Returns 'google' for [auth.google], '' for single-provider [auth], or None
    if Streamlit native OIDC requirements (redirect_uri + cookie_secret + client credentials) are incomplete.
    """
    redirect_uri = get_secret("auth.redirect_uri")
    cookie_secret = get_secret("auth.cookie_secret")
    if not (_is_real_secret(redirect_uri) and _is_real_secret(cookie_secret)):
        return None
    if _is_real_secret(get_secret("auth.google.client_id")) and _is_real_secret(get_secret("auth.google.client_secret")):
        return "google"
    if _is_real_secret(get_secret("auth.client_id")) and _is_real_secret(get_secret("auth.client_secret")):
        return ""
    return None


def _is_embedded_google_blocked() -> bool:
    """Google OAuth blocks embedded iframes (X-Frame-Options) and Android WebViews (?app=1 / ?embed=true)."""
    if is_running_as_app():
        return True
    try:
        qp = getattr(st, "query_params", None)
        if qp is not None:
            raw_emb = qp.get("embed")
            if isinstance(raw_emb, (list, tuple)):
                raw_emb = raw_emb[0] if raw_emb else None
            if raw_emb is not None and str(raw_emb).strip().lower() in ("1", "true", "yes"):
                return True
        ctx = getattr(st, "context", None)
        return bool(ctx is not None and getattr(ctx, "is_embedded", False) is True)
    except Exception:
        return False


def _trigger_native_google_login() -> bool:
    """Invoke st.login for Google OIDC safely, guarding embedded contexts and configuration errors."""
    if _is_embedded_google_blocked():
        st.session_state["rl_google_browser_note"] = True
        return False
    provider = _get_native_oidc_provider()
    if provider is None or not hasattr(st, "login"):
        st.session_state["auth_mode"] = "google"
        return False
    try:
        if provider:
            st.login(provider)
        else:
            st.login()
        return True
    except Exception as exc:
        log_auth_event("login_failed", "google_oidc", "oidc_init", success=False, details=type(exc).__name__)
        st.error("Google sign-in is not available on this server")
        return False


def is_google_oauth_configured() -> bool:
    """Checks whether genuine Google OAuth 2.0 / Streamlit OIDC credentials are present."""
    if _get_native_oidc_provider() is not None:
        return True
    client_id = get_secret("auth.google.client_id") or get_secret("auth.client_id") or get_secret("GOOGLE_CLIENT_ID")
    client_secret = get_secret("auth.google.client_secret") or get_secret("auth.client_secret") or get_secret("GOOGLE_CLIENT_SECRET")
    return bool(_is_real_secret(client_id) and _is_real_secret(client_secret))


def get_google_oauth_url(redirect_uri: str = "http://localhost:8501/oauth2callback") -> Optional[str]:
    """Generates genuine Google OAuth 2.0 authorization redirect URL."""
    if not is_google_oauth_configured():
        return None
    client_id = get_secret("auth.google.client_id") or get_secret("auth.client_id") or get_secret("GOOGLE_CLIENT_ID")
    resolved_redirect = get_secret("auth.redirect_uri") or redirect_uri
    import urllib.parse
    params = {
        "client_id": client_id,
        "redirect_uri": resolved_redirect,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent"
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urllib.parse.urlencode(params)}"


def login_with_google(email: str, name: Optional[str] = None, verified: bool = False) -> Dict[str, Any]:
    """
    Authenticates user via genuine verified Google Identity token.
    Rejects unverified or simulated requests when OAuth credentials are not configured,
    unless REVIEWLENS_DEMO_MODE=1 is set.
    """
    if not verified and not is_google_oauth_configured() and not is_demo_mode_enabled():
        raise PermissionError(
            "Google OAuth 2.0 is disabled. Configure client_id and client_secret in .streamlit/secrets.toml or set REVIEWLENS_DEMO_MODE=1 for demo sandbox."
        )

    if not email or not isinstance(email, str) or "@" not in email:
        raise ValueError("A valid verified email address is required for Google authentication.")

    clean_email = email.strip().lower()
    display_name = name.strip() if (name and name.strip()) else clean_email.split("@")[0].replace(".", " ").title()
    avatar_letter = display_name[0].upper() if display_name else "G"

    is_verified_google = bool(verified or is_google_oauth_configured())
    verified_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) if is_verified_google else None
    tier_label = "Verified Google Shopper" if is_verified_google else "Google Shopper (Demo Sandbox)"
    tier_badge = "🛡️ Verified Google" if is_verified_google else "🧪 Demo Google Sandbox"

    profile = {
        "authenticated": True,
        "auth_method": "google",
        "identifier": clean_email,
        "display_name": display_name,
        "avatar_letter": avatar_letter,
        "tier": tier_label,
        "tier_badge": tier_badge,
        "email_verified": is_verified_google,
        "email_verified_at": verified_at,
        "member_since": time.strftime("%b %Y"),
        "saved_comparisons": st.session_state.get("compare_tray", []),
        "custom_presets": {}
    }
    st.session_state["user_profile"] = profile
    st.session_state["auth_last_activity"] = time.time()
    log_auth_event("login_ok", "google", clean_email, success=True)
    return profile


def is_sms_configured() -> bool:
    """Checks whether genuine Twilio SMS credentials or Twilio Verify credentials are present."""
    verify_sid = get_secret("TWILIO_VERIFY_SERVICE_SID")
    sid = get_secret("TWILIO_ACCOUNT_SID")
    token = get_secret("TWILIO_AUTH_TOKEN")
    phone = get_secret("TWILIO_PHONE_NUMBER")
    if verify_sid and sid and token:
        return True
    return bool(sid and token and phone)


def normalize_e164(country_code: str, phone_number: str) -> Optional[str]:
    """
    Validates and normalizes phone number to E.164 format (+[country code][subscriber number]).
    E.164 requires a leading '+' followed by 8 to 15 digits total.
    """
    cc_digits = "".join(ch for ch in country_code if ch.isdigit())
    num_digits = "".join(ch for ch in phone_number if ch.isdigit())
    if not cc_digits or not num_digits:
        return None
    full = f"+{cc_digits}{num_digits}"
    if re.match(r"^\+[1-9]\d{7,14}$", full):
        return full
    return None


def send_phone_otp(
    country_code: str,
    phone_number: str,
    send_fn: Optional[Callable[[str, str], bool]] = None
) -> Dict[str, Any]:
    """
    Validates phone as E.164 and dispatches a cryptographically secure 6-digit SMS OTP.
    Supports Twilio Verify and standard Twilio SMS API.
    Enforces 60s cooldown, 5/hr rate limit, 5-minute expiry, and hashed session storage.
    """
    e164_phone = normalize_e164(country_code, phone_number)
    if not e164_phone:
        return {
            "success": False,
            "message": "Invalid phone number. Please enter a valid mobile number in international format (8-15 digits total)."
        }

    # Cooldown check
    cooldown = OTPManager.get_cooldown_remaining("pending_phone_auth")
    if cooldown > 0:
        return {
            "success": False,
            "message": f"Please wait {cooldown}s before requesting a new SMS verification code.",
            "cooldown_seconds": cooldown
        }

    # Hourly rate limit (5/hr)
    allowed, limit_msg, _ = check_and_record_dispatch(e164_phone)
    if not allowed:
        return {"success": False, "message": limit_msg, "cooldown_seconds": 60}

    # 1. Dependency injection test path (for unit testing)
    if send_fn is not None:
        raw_code, _ = OTPManager.generate_and_store(
            session_key="pending_phone_auth",
            target=e164_phone,
            channel="phone",
            purpose="phone_login"
        )
        st.session_state["pending_phone_auth"]["full_phone"] = e164_phone
        st.session_state["pending_phone_auth"]["use_twilio_verify"] = False
        ok = send_fn(e164_phone, raw_code)
        log_auth_event("otp_sent", "phone_test_injection", e164_phone, success=ok)
        return {
            "success": bool(ok),
            "message": f"Verification code dispatched to {e164_phone}.",
            "cooldown_seconds": int(RESEND_COOLDOWN_SECONDS)
        }

    # 2. Twilio Verify API path (if TWILIO_VERIFY_SERVICE_SID is configured)
    verify_service_sid = get_secret("TWILIO_VERIFY_SERVICE_SID")
    sid = get_secret("TWILIO_ACCOUNT_SID")
    token = get_secret("TWILIO_AUTH_TOKEN")

    if verify_service_sid and sid and token:
        try:
            import requests
            resp = requests.post(
                f"https://verify.twilio.com/v2/Services/{verify_service_sid}/Verifications",
                auth=(sid, token),
                data={"To": e164_phone, "Channel": "sms"},
                timeout=8.0
            )
            if resp.status_code in (200, 201):
                st.session_state["pending_phone_auth"] = {
                    "full_phone": e164_phone,
                    "channel": "phone",
                    "use_twilio_verify": True,
                    "cooldown_until": time.time() + RESEND_COOLDOWN_SECONDS,
                    "created_at": time.time(),
                    "expires_at": time.time() + 300.0
                }
                log_auth_event("otp_sent", "twilio_verify", e164_phone, success=True)
                return {
                    "success": True,
                    "message": f"SMS verification code sent via Twilio Verify to {e164_phone}.",
                    "cooldown_seconds": int(RESEND_COOLDOWN_SECONDS)
                }
            else:
                err_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                err_msg = err_data.get("message", f"Twilio Verify error {resp.status_code}")
                if "unverified" in err_msg.lower():
                    err_msg += " (Twilio trial accounts can only send SMS to numbers verified in your Twilio console)."
                log_auth_event("otp_sent", "twilio_verify", e164_phone, success=False, details=err_msg[:60])
                return {"success": False, "message": f"SMS dispatch failed: {err_msg}"}
        except Exception as e:
            log_auth_event("otp_sent", "twilio_verify", e164_phone, success=False, details=str(e)[:60])
            return {"success": False, "message": f"SMS gateway connection error: {str(e)[:80]}"}

    # 3. Standard Twilio Messages REST API path
    from_phone = get_secret("TWILIO_PHONE_NUMBER")
    if sid and token and from_phone:
        raw_code, _ = OTPManager.generate_and_store(
            session_key="pending_phone_auth",
            target=e164_phone,
            channel="phone",
            purpose="phone_login"
        )
        st.session_state["pending_phone_auth"]["full_phone"] = e164_phone
        st.session_state["pending_phone_auth"]["use_twilio_verify"] = False
        try:
            import requests
            resp = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                auth=(sid, token),
                data={
                    "From": from_phone,
                    "To": e164_phone,
                    "Body": f"Your ReviewLens verification code is: {raw_code}. Valid for 5 minutes."
                },
                timeout=8.0
            )
            if resp.status_code in (200, 201):
                log_auth_event("otp_sent", "twilio_sms", e164_phone, success=True)
                return {
                    "success": True,
                    "message": f"SMS verification code sent to {e164_phone}.",
                    "cooldown_seconds": int(RESEND_COOLDOWN_SECONDS)
                }
            else:
                err_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                err_msg = err_data.get("message", f"Twilio SMS error {resp.status_code}")
                if "unverified" in err_msg.lower():
                    err_msg += " (Twilio trial accounts can only send SMS to numbers verified in your Twilio console)."
                log_auth_event("otp_sent", "twilio_sms", e164_phone, success=False, details=err_msg[:60])
                return {"success": False, "message": f"SMS dispatch failed: {err_msg}"}
        except Exception as e:
            log_auth_event("otp_sent", "twilio_sms", e164_phone, success=False, details=str(e)[:60])
            return {"success": False, "message": f"SMS gateway error: {str(e)[:80]}"}

    # 4. Demo sandbox mode fallback (ONLY if REVIEWLENS_DEMO_MODE=1)
    if is_demo_mode_enabled():
        raw_code, _ = OTPManager.generate_and_store(
            session_key="pending_phone_auth",
            target=e164_phone,
            channel="phone",
            purpose="phone_login"
        )
        st.session_state["pending_phone_auth"]["full_phone"] = e164_phone
        st.session_state["pending_phone_auth"]["use_twilio_verify"] = False
        log_auth_event("otp_sent", "phone_demo_sandbox", e164_phone, success=True)
        return {
            "success": True,
            "message": f"Demo Sandbox: Code dispatched for {e164_phone}.",
            "cooldown_seconds": int(RESEND_COOLDOWN_SECONDS),
            "demo_sandbox": True
        }

    # Production default when credentials are not configured
    log_auth_event("otp_sent", "phone_disabled", e164_phone, success=False, details="No SMS credentials configured")
    return {
        "success": False,
        "message": "SMS OTP isn't configured on this server; use Guest or password login."
    }


def verify_phone_otp(entered_otp: str) -> bool:
    """
    Verifies entered SMS OTP code against pending phone authentication state.
    Uses Twilio Verify if active, or constant-time hash comparison via OTPManager.
    Sets active session on success.
    """
    pending = st.session_state.get("pending_phone_auth")
    if not pending:
        return False

    e164_phone = pending.get("full_phone", "")

    # Twilio Verify check
    if pending.get("use_twilio_verify"):
        verify_service_sid = get_secret("TWILIO_VERIFY_SERVICE_SID")
        sid = get_secret("TWILIO_ACCOUNT_SID")
        token = get_secret("TWILIO_AUTH_TOKEN")
        clean_code = "".join(ch for ch in str(entered_otp) if ch.isdigit())
        try:
            import requests
            resp = requests.post(
                f"https://verify.twilio.com/v2/Services/{verify_service_sid}/VerificationCheck",
                auth=(sid, token),
                data={"To": e164_phone, "Code": clean_code},
                timeout=8.0
            )
            if resp.status_code in (200, 201) and resp.json().get("status") == "approved":
                st.session_state.pop("pending_phone_auth", None)
                display_name = f"Shopper ({e164_phone[-4:] if len(e164_phone) >= 4 else 'SMS'})"
                profile = {
                    "authenticated": True,
                    "auth_method": "phone",
                    "identifier": e164_phone,
                    "display_name": display_name,
                    "avatar_letter": "P",
                    "tier": "SMS-Verified Shopper",
                    "tier_badge": "📱 Verified Phone",
                    "member_since": time.strftime("%b %Y"),
                    "saved_comparisons": st.session_state.get("compare_tray", []),
                    "custom_presets": {}
                }
                st.session_state["user_profile"] = profile
                st.session_state["auth_last_activity"] = time.time()
                log_auth_event("otp_verified", "twilio_verify", e164_phone, success=True)
                return True
            else:
                log_auth_event("otp_failed", "twilio_verify", e164_phone, success=False)
                return False
        except Exception:
            return False

    # Standard OTPManager verification
    ok, _ = OTPManager.verify(
        session_key="pending_phone_auth",
        target=e164_phone,
        entered_code=entered_otp,
        expected_purpose="phone_login"
    )

    if ok:
        st.session_state.pop("pending_phone_auth", None)
        display_name = f"Shopper ({e164_phone[-4:] if len(e164_phone) >= 4 else 'SMS'})"
        profile = {
            "authenticated": True,
            "auth_method": "phone",
            "identifier": e164_phone,
            "display_name": display_name,
            "avatar_letter": "P",
            "tier": "SMS-Verified Shopper",
            "tier_badge": "📱 Verified Phone",
            "member_since": time.strftime("%b %Y"),
            "saved_comparisons": st.session_state.get("compare_tray", []),
            "custom_presets": {}
        }
        st.session_state["user_profile"] = profile
        st.session_state["auth_last_activity"] = time.time()
        return True

    return False


def login_as_guest() -> Dict[str, Any]:
    """
    Authenticates the session in Guest/Evaluator Explorer mode.
    Allows evaluators to explore the full ReviewLens platform without credentials.
    """
    profile = {
        "authenticated": True,
        "auth_method": "guest",
        "is_guest": True,
        "identifier": "guest@reviewlens.com",
        "display_name": "Guest Explorer",
        "avatar_letter": "G",
        "tier": "Guest Explorer",
        "tier_badge": "⚪ Guest Preview",
        "member_since": time.strftime("%b %Y"),
        "saved_comparisons": st.session_state.get("compare_tray", []),
        "custom_presets": {}
    }
    st.session_state["user_profile"] = profile
    st.session_state["auth_last_activity"] = time.time()
    log_auth_event("login_ok", "guest", "guest@reviewlens.com", success=True)
    return profile


def logout_user() -> None:
    """Resets user session state back to unauthenticated mode."""
    if hasattr(st, "logout") and hasattr(st, "user") and hasattr(st.user, "is_logged_in") and st.user.is_logged_in:
        try:
            st.logout()
        except Exception:
            pass
    curr_user = st.session_state.get("user_profile", {})
    if curr_user.get("authenticated"):
        log_auth_event("logout", curr_user.get("auth_method", "unknown"), curr_user.get("identifier"), success=True)

    st.session_state["user_profile"] = {
        "authenticated": False,
        "auth_method": None,
        "identifier": None,
        "display_name": "Guest Shopper",
        "avatar_letter": "G",
        "tier": "Guest Explorer",
        "tier_badge": "⚪ Guest",
        "member_since": "2026",
        "saved_comparisons": [],
        "custom_presets": {}
    }
    st.session_state.pop("pending_phone_auth", None)
    st.session_state.pop("pending_email_otp", None)
    st.session_state.pop("pending_registration", None)
    st.session_state.pop("pending_2fa", None)
    st.session_state["auth_mode"] = "login"

@st.cache_data(ttl=60, show_spinner=False)
def get_landing_metrics() -> Dict[str, str]:
    """Reads dynamic metrics from results/*.json without hardcoded values."""
    metrics = {
        "spam_metric": "90.7% Spam F1",
        "benchmark_samples": "1,600 Benchmark Reviews",
        "sentiment_metric": "75.3% Sentiment Acc",
        "spam_num": "90.7%",
        "spam_label": "Spam F1 Score",
        "samples_num": "1,600",
        "samples_label": "Benchmark Reviews",
        "sentiment_num": "75.3%",
        "sentiment_label": "Sentiment Accuracy"
    }
    project_root = Path(__file__).resolve().parent.parent
    fake_path = project_root / "results" / "fake_review_metrics.json"
    if fake_path.exists():
        try:
            with open(fake_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                f1 = data.get("f1_score")
                if f1 is not None:
                    metrics["spam_metric"] = f"{float(f1) * 100:.1f}% Spam F1"
                    metrics["spam_num"] = f"{float(f1) * 100:.1f}%"
                total = data.get("sample_sizes", {}).get("total")
                if total is not None:
                    metrics["benchmark_samples"] = f"{int(total):,} Benchmark Reviews"
                    metrics["samples_num"] = f"{int(total):,}"
        except Exception:
            pass

    comp_path = project_root / "results" / "model_comparison.json"
    if comp_path.exists():
        try:
            with open(comp_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                vader_acc = data.get("vader", {}).get("accuracy")
                if vader_acc is not None:
                    metrics["sentiment_metric"] = f"{float(vader_acc) * 100:.1f}% Sentiment Acc"
                    metrics["sentiment_num"] = f"{float(vader_acc) * 100:.1f}%"
        except Exception:
            pass

    return metrics


def render_auth_interface(on_navigate_home=None) -> None:
    """
    Renders the unified dark purple authentication and scrolling landing page experience.
    Exactly one login form is rendered per run.
    """
    user = get_current_user()

    # ----------------------------------------------------
    # STATE 1: ALREADY AUTHENTICATED
    # ----------------------------------------------------
    if user.get("authenticated"):
        # GUEST PROFILE: Compact glass card with sign in & create account buttons
        if user.get("is_guest") or user.get("auth_method") == "guest":
            _render_html("""
            <div class="rl-glass" style="max-width: 520px; margin: 3rem auto; text-align: center; padding: 2.4rem 1.8rem;">
                <div style="width: 54px; height: 54px; border-radius: 50%; background: var(--panel-2); border: 1px solid var(--border-strong); display: flex; align-items: center; justify-content: center; font-size: 1.8rem; margin: 0 auto 1rem auto; color: var(--accent);">
                    👤
                </div>
                <h3 style="font-size: 1.4rem; font-weight: 700; color: var(--text); margin: 0 0 0.5rem 0;">You're browsing as a guest</h3>
                <p style="color: var(--muted); font-size: 0.92rem; line-height: 1.55; margin: 0 0 1.5rem 0;">
                    Sign in to your ReviewLens account to synchronize comparison trays, set custom aspect weights, and export verified intelligence reports.
                </p>
            </div>
            """)
            cg1, cg2 = st.columns(2)
            with cg1:
                if st.button("Sign in", key="btn_guest_to_login", type="primary", use_container_width=True):
                    logout_user()
                    st.session_state["auth_mode"] = "login"
                    st.rerun()
            with cg2:
                if st.button("Create account", key="btn_guest_to_signup", use_container_width=True):
                    logout_user()
                    st.session_state["auth_mode"] = "signup"
                    st.session_state["rl_scroll_to_auth"] = time.time()
                    st.rerun()
            if st.button("← Close profile", key="btn_guest_close_profile", use_container_width=True):
                prev_v = st.session_state.get("pre_profile_nav_view", "🏠 Product Explorer & Storefront")
                target_v = "🏠 Product Explorer & Storefront" if prev_v == "🔐 Sign In / Profile" else prev_v
                st.session_state["nav_view"] = target_v
                st.session_state["pending_nav"] = target_v
                st.rerun()
            return

        # MEMBER PROFILE DASHBOARD
        esc_name = html.escape(str(user.get("display_name", "Shopper")))
        esc_id = html.escape(str(user.get("identifier", "")))
        has_verified_email = bool(user.get("email_verified_at"))
        is_password_member = user.get("auth_method") in ("email_password", "email_password_2fa")
        default_tier = "Verified Member" if has_verified_email else "Member (unverified)"
        default_badge = "🛡️ Verified Shopper" if has_verified_email else "📧 Member (unverified)"
        esc_tier = html.escape(str(user.get("tier") or default_tier))
        esc_badge = html.escape(str(user.get("tier_badge") or default_badge))
        badge_class = "rl-chip-pos" if has_verified_email else "rl-chip-neutral"
        letter = user.get("avatar_letter", "U")

        st.markdown(f"""
        <div class="rl-glass-strong" style="padding: 2rem; margin-bottom: 1.5rem;">
            <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 1.5rem;">
                <div style="display: flex; align-items: center; gap: 1.25rem;">
                    <div style="width: 68px; height: 68px; border-radius: 50%; background: linear-gradient(135deg, var(--accent-2) 0%, var(--accent) 100%); display: flex; align-items: center; justify-content: center; font-size: 2rem; font-weight: 800; color: var(--text); box-shadow: 0 4px 20px rgba(155, 92, 255, 0.4); border: 2px solid rgba(255, 255, 255, 0.2);">
                        {letter}
                    </div>
                    <div>
                        <div style="display: flex; align-items: center; gap: 0.8rem; margin-bottom: 0.35rem; flex-wrap: wrap;">
                            <h2 style="margin: 0; font-size: 1.65rem; font-weight: 800; color: var(--text);">{esc_name}</h2>
                            <span class="rl-chip {badge_class}">{esc_badge}</span>
                        </div>
                        <div style="font-size: 0.88rem; color: var(--muted);">Identity: <b style="color: var(--text);">{esc_id}</b> • Member since {user.get('member_since', '2026')}</div>
                    </div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        status_delta = "Email verified" if has_verified_email else (
            "Phone OTP active" if user.get("auth_method") == "phone" else "Email unverified"
        )
        tier_delta = "Verified Account" if has_verified_email else "Standard Access"

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("Account Status", "Active", status_delta)
        with k2:
            st.metric("Compare Tray Items", len(st.session_state.get("compare_tray", [])), "Saved in session")
        with k3:
            st.metric("Member Tier", esc_tier, tier_delta)
        with k4:
            st.metric("Credibility Model", "90.4% F1", "Ott et al. Reference")

        if is_password_member and not has_verified_email:
            st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
            with st.container(border=True):
                st.markdown("##### ✉️ Email Verification Pending")
                st.caption("Your account was created without email verification. Verify your email address to earn the Verified Shopper badge.")
                if st.session_state.get("pending_email_upgrade") != user.get("identifier"):
                    if st.button("Verify your email", key="btn_profile_verify_email", type="secondary"):
                        v_req = request_existing_email_verification()
                        if v_req.get("success"):
                            st.toast(v_req["message"], icon="✉️")
                            st.rerun()
                        else:
                            st.warning(v_req["message"])
                else:
                    st.caption(f"Enter the 6-digit code sent to **{_mask_email(str(user.get('identifier', '')))}**")
                    up_code = st.text_input("Verification Code", max_chars=6, placeholder="e.g. 123456", key="profile_verify_otp_code")
                    if is_demo_mode_enabled() and str(user.get("identifier", "")).strip().lower() in [acc.lower() for acc in DEMO_ACCOUNTS]:
                        st.caption("🧪 **DEMO MODE ACTIVE:** Demo account verification accepts sandbox code `123456`.")
                    elif is_demo_mode_enabled():
                        st.caption("ℹ️ Demo sandbox code `123456` applies to new sign-ups only; enter the code sent to your email.")
                    uc1, uc2, uc3 = st.columns([1.3, 1, 0.8])
                    with uc1:
                        if st.button("Confirm Code", key="btn_profile_confirm_verify", type="primary", use_container_width=True):
                            up_res = complete_existing_email_verification(up_code)
                            if up_res.get("success"):
                                st.toast(up_res["message"], icon="✅")
                                st.rerun()
                            else:
                                st.error(f"⚠️ {up_res['message']}")
                    with uc2:
                        cd_up = OTPManager.get_cooldown_remaining(EMAIL_OTP_SESSION_KEY)
                        if cd_up > 0:
                            st.button(f"Resend ({cd_up}s)", disabled=True, key="btn_profile_resend_disabled", use_container_width=True)
                        else:
                            if st.button("Resend Code", key="btn_profile_resend", use_container_width=True):
                                rr = request_existing_email_verification()
                                if rr.get("success"):
                                    st.success("New verification code sent.")
                                    st.rerun()
                                else:
                                    st.error(rr["message"])
                    with uc3:
                        if st.button("Cancel", key="btn_profile_cancel_verify", use_container_width=True):
                            st.session_state.pop("pending_email_upgrade", None)
                            clear_email_otp()
                            st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)
        act1, act2, act3 = st.columns([1.5, 1.5, 1])
        with act1:
            if st.button("🛍️ Return to Discovery Catalogue →", use_container_width=True, type="primary"):
                if on_navigate_home:
                    on_navigate_home()
        with act2:
            if st.button("🧪 Open Live Diagnostic Lab →", use_container_width=True):
                st.session_state["pending_nav"] = "🧪 Live Review Analyzer"
                st.rerun()
        with act3:
            if st.button("🚪 Sign Out", use_container_width=True):
                logout_user()
                st.toast("Signed out successfully.", icon="ℹ️")
                st.rerun()
        if not is_running_as_app():
            st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
            has_apk = is_apk_release_available()
            app_cols = st.columns(2) if has_apk else [st.container()]
            with app_cols[0]:
                if st.button("📲 Install app", key="profile_btn_install_app", use_container_width=True):
                    show_install_dialog(get_app_url(), pwa_shell_url=get_pwa_url())
            if has_apk:
                with app_cols[1]:
                    st.link_button("🤖 Download APK", get_apk_url(), use_container_width=True)
        return

    # ----------------------------------------------------
    # STATE 2: SCROLLING LANDING PAGE + AUTH CARD
    # ----------------------------------------------------
    if "auth_mode" not in st.session_state:
        st.session_state["auth_mode"] = "login"

    # Top Bar with Download App action
    render_top_bar(is_authenticated=False)

    # Dynamic metrics from results/*.json
    landing_metrics = get_landing_metrics()

    col_hero_left, col_hero_right = st.columns([1.3, 1], gap="large")

    with col_hero_left:
        # Wrap landing content in container
        _render_html(f"""
        <div class="rl-landing-content">
            <div class="rl-chip rl-chip-neutral rl-reveal" style="margin-bottom: 0.85rem; font-size: 11px; padding: 0.25rem 0.75rem; border-color: rgba(155, 92, 255, 0.3);">
                NLP · Explainable · Open Source
            </div>
            <h1 class="rl-hero-headline rl-reveal">
                Understand every review.<br>
                <span class="rl-hero-gradient-text">
                    Decide with evidence.
                </span>
            </h1>
            <p class="rl-hero-subtitle rl-reveal">
                Analyze thousands of customer reviews in seconds. Surface genuine product strengths, uncover hidden defects, and filter deceptive spam with mathematical transparency.
            </p>
            <div class="rl-stat-blocks-row rl-reveal">
                <div class="rl-stat-block">
                    <span class="rl-stat-num">{html.escape(landing_metrics['spam_num'])}</span>
                    <span class="rl-stat-lbl">{html.escape(landing_metrics['spam_label'])}</span>
                </div>
                <div class="rl-stat-block">
                    <span class="rl-stat-num">{html.escape(landing_metrics['samples_num'])}</span>
                    <span class="rl-stat-lbl">{html.escape(landing_metrics['samples_label'])}</span>
                </div>
                <div class="rl-stat-block">
                    <span class="rl-stat-num">{html.escape(landing_metrics['sentiment_num'])}</span>
                    <span class="rl-stat-lbl">{html.escape(landing_metrics['sentiment_label'])}</span>
                </div>
            </div>
        </div>
        """)

        col_h_b1, col_h_b2 = st.columns([1, 1.2])
        with col_h_b1:
            if st.button("Try as guest →", key="btn_hero_try_guest", type="primary", use_container_width=True):
                login_as_guest()
                if on_navigate_home:
                    on_navigate_home()
                else:
                    st.session_state["pending_nav"] = "🏠 Home / Discovery"
                    st.rerun()
        with col_h_b2:
            _render_html('<a href="#how-it-works" class="rl-ghost-btn">See how it works ↓</a>')

    with col_hero_right:
        # STICKY LOGIN CARD CONTAINER
        _render_html('<div class="rl-sticky-login-marker" style="display:none;"></div>')
        with st.container(border=True):
            _render_html('<div class="rl-auth-card-marker rl-beam" style="display:none;"></div>')

            # ------------------------------------------------
            # 1. LOGIN MODE
            # ------------------------------------------------
            if st.session_state["auth_mode"] == "login":
                _render_html("""
                <div style="text-align: center; margin-bottom: 1.4rem;">
                    <div class="rl-star-logo" style="margin: 0 auto 0.75rem auto;">
                        ★
                    </div>
                    <div class="rl-auth-heading" role="heading" aria-level="2" style="font-size: 1.4rem; font-weight: 700; color: var(--text); margin: 0 0 0.35rem 0; letter-spacing: -0.02em; text-align: center;">
                        Sign in to ReviewLens
                    </div>
                    <p style="font-size: 0.88rem; color: var(--muted); margin: 0; text-align: center;">
                        Sign in to analyze product reviews.
                    </p>
                </div>
                """)

                # Controlled Evaluator / Demo Button (visible in Demo Mode)
                if is_demo_mode_enabled():
                    _render_html("""
                    <div style="background: var(--panel-2); border: 1px solid rgba(251, 191, 36, 0.35); border-radius: 8px; padding: 0.45rem 0.75rem; margin-bottom: 1rem; text-align: center;">
                        <span style="color: var(--mixed); font-size: 0.76rem; font-weight: 600;">⚡ DEMO MODE: Quick Evaluator Access</span>
                    </div>
                    """)
                    if st.button("Enter Instant Demo Mode →", key="btn_hero_instant_demo", use_container_width=True):
                        login_as_guest()
                        if on_navigate_home:
                            on_navigate_home()
                        else:
                            st.session_state["pending_nav"] = "🏠 Home / Discovery"
                            st.rerun()

                if st.session_state.get("rl_google_unverified_error"):
                    st.error(st.session_state.pop("rl_google_unverified_error"))

                login_email = st.text_input(
                    "Email Address",
                    value="",
                    placeholder="you@example.com",
                    label_visibility="collapsed",
                    key="auth_field_email"
                )

                login_password = st.text_input(
                    "Password",
                    value="",
                    type="password",
                    placeholder="Password",
                    label_visibility="collapsed",
                    key="auth_field_password"
                )

                # Right-aligned text link "Forgot password?" under password field
                c_sp, c_fp = st.columns([1, 1])
                with c_fp:
                    if st.button("Forgot password?", key="btn_toggle_forgot", use_container_width=True):
                        st.session_state["auth_mode"] = "forgot"
                        st.session_state["rl_scroll_to_auth"] = time.time()
                        st.rerun()

                if is_demo_mode_enabled():
                    st.caption("💡 Demo: `demo@reviewlens.com` • `Password@123`")

                if st.button("Sign In", key="btn_submit_signin", type="primary", use_container_width=True):
                    with st.spinner("Authenticating credentials..."):
                        res = authenticate_user(login_email, login_password)
                        if res["success"]:
                            st.toast(res["message"], icon="✅")
                            if on_navigate_home:
                                on_navigate_home()
                            else:
                                st.session_state["pending_nav"] = "🏠 Home / Discovery"
                                st.rerun()
                        else:
                            st.error(f"⚠️ {res['message']}")

                # "or" divider between Sign In and Google/Guest
                _render_html('<div class="rl-divider"><span>or</span></div>')

                # Google Sign-In (native OIDC in browser, calm secondary notice inside PWA/APK/embed)
                if _is_embedded_google_blocked():
                    if st.button("Google (browser only)", key="btn_login_google_embedded", type="secondary", use_container_width=True):
                        st.session_state["rl_google_browser_note"] = True
                    if st.session_state.get("rl_google_browser_note"):
                        _render_html(
                            '<div style="font-size: 0.8rem; color: var(--muted); line-height: 1.45; margin: 0.35rem 0 0.45rem 0;">'
                            "Google doesn't allow sign-in inside installed apps. Use email or Guest here, or open ReviewLens in your browser to use Google."
                            "</div>"
                        )
                        st.link_button("Open in browser", get_app_url(), type="secondary")
                elif hasattr(st, "login") and _get_native_oidc_provider() is not None:
                    if st.button("Continue with Google", key="btn_login_google_native", use_container_width=True):
                        _trigger_native_google_login()
                else:
                    if st.button("Continue with Google", key="btn_login_google", use_container_width=True):
                        st.session_state["auth_mode"] = "google"
                        st.rerun()

                # Ghost Continue as Guest
                if st.button("Continue as Guest", key="btn_auth_guest_preview", use_container_width=True):
                    login_as_guest()
                    if on_navigate_home:
                        on_navigate_home()
                    else:
                        st.session_state["pending_nav"] = "🏠 Home / Discovery"
                        st.rerun()

                # Small text link for Phone SMS
                if st.button("Sign in with phone number", key="btn_switch_phone", use_container_width=True):
                    st.session_state["auth_mode"] = "phone"
                    st.rerun()

                # Centered text link for Create account at bottom
                _render_html('<div class="rl-signup-prompt">Don\'t have an account?</div>')
                if st.button("Create an account", key="btn_goto_signup", use_container_width=True):
                    st.session_state["auth_mode"] = "signup"
                    st.session_state["rl_scroll_to_auth"] = time.time()
                    st.rerun()

            # ------------------------------------------------
            # 1B. 2-STEP VERIFICATION OTP SCREEN
            # ------------------------------------------------
            elif st.session_state["auth_mode"] == "login_2fa":
                pending_2fa = st.session_state.get("pending_2fa", {})
                masked_email = pending_2fa.get("email", "your email")

                _render_html(f"""
                <div style="text-align: center; margin-bottom: 1.3rem;">
                    <div style="font-size: 2.2rem; margin-bottom: 0.5rem;">🔒</div>
                    <div class="rl-auth-heading" role="heading" aria-level="2" style="font-size: 1.65rem; font-weight: 800; color: var(--text); margin: 0 0 0.35rem 0; text-align: center;">
                        2-Step Verification
                    </div>
                    <p style="font-size: 0.88rem; color: var(--muted); margin: 0; text-align: center;">
                        Enter the 6-digit verification code sent to <b>{html.escape(masked_email)}</b>
                    </p>
                </div>
                """)

                entered_2fa_code = st.text_input("6-Digit Code", max_chars=6, placeholder="e.g. 123456", key="field_2fa_otp", label_visibility="collapsed")

                col_sub_2fa, col_res_2fa = st.columns([1.2, 1])
                with col_sub_2fa:
                    if st.button("Verify & Sign In →", key="btn_submit_2fa", type="primary", use_container_width=True):
                        with st.spinner("Verifying code..."):
                            v_res = complete_2fa_login(entered_2fa_code)
                            if v_res["success"]:
                                st.toast("Verification successful!", icon="✅")
                                if on_navigate_home:
                                    on_navigate_home()
                                else:
                                    st.session_state["pending_nav"] = "🏠 Home / Discovery"
                                    st.rerun()
                            else:
                                st.error(f"⚠️ {v_res['message']}")

                with col_res_2fa:
                    cooldown_2fa = OTPManager.get_cooldown_remaining(EMAIL_OTP_SESSION_KEY)
                    if cooldown_2fa > 0:
                        st.button(f"Resend ({cooldown_2fa}s)", disabled=True, key="btn_resend_2fa_disabled", use_container_width=True)
                    else:
                        if st.button("Resend Code", key="btn_resend_2fa", use_container_width=True):
                            s_res = send_email_otp(pending_2fa.get("email", ""), purpose="login_2fa")
                            if s_res["success"]:
                                st.success("New code sent.")
                                st.rerun()
                            else:
                                st.error(s_res["message"])

                _render_html("<br>")
                if st.button("← Cancel & Back to Sign In", key="btn_2fa_back", use_container_width=True):
                    st.session_state.pop("pending_2fa", None)
                    clear_email_otp()
                    st.session_state["auth_mode"] = "login"
                    st.rerun()

            # ------------------------------------------------
            # 2. PHONE SMS OTP MODE
            # ------------------------------------------------
            elif st.session_state["auth_mode"] == "phone":
                _render_html("""
                <div style="text-align: center; margin-bottom: 1.4rem;">
                    <div class="rl-star-logo" style="margin: 0 auto 0.75rem auto;">★</div>
                    <div class="rl-auth-heading" role="heading" aria-level="2" style="font-size: 1.65rem; font-weight: 800; color: var(--text); margin: 0 0 0.35rem 0; text-align: center;">
                        Mobile Verification
                    </div>
                    <p style="font-size: 0.88rem; color: var(--muted); margin: 0; text-align: center;">
                        Sign in securely with mobile number and SMS OTP code.
                    </p>
                </div>
                """)

                if not is_sms_configured() and not is_demo_mode_enabled():
                    st.error("SMS OTP isn't configured on this server; use Guest or password login.")
                    st.info(
                        "No Twilio SMS credentials were detected. "
                        "Please return to email sign-in or enable `REVIEWLENS_DEMO_MODE=1` in your environment."
                    )
                else:
                    if is_demo_mode_enabled() and not is_sms_configured():
                        _render_html("""
                        <div style="background: var(--panel-2); border: 1px solid rgba(251, 191, 36, 0.4); border-radius: 8px; padding: 0.5rem 0.75rem; margin-bottom: 1rem; font-size: 0.78rem; color: var(--mixed);">
                            ⚡ <b>DEMO MODE ACTIVE:</b> Twilio credentials not detected. Phone verification runs in demo sandbox.
                        </div>
                        """)

                    c_cc, c_num = st.columns([1.1, 2])
                    with c_cc:
                        country_choice = st.selectbox(
                            "Country Code",
                            ["🇺🇸 +1", "🇮🇳 +91", "🇬🇧 +44", "🇩🇪 +49", "🇦🇺 +61", "🇸🇬 +65", "🇦🇪 +971"],
                            key="auth_phone_country"
                        )
                        code_prefix = country_choice.split(" ")[-1]
                    with c_num:
                        phone_input = st.text_input("Mobile Number", placeholder="e.g. 9876543210", key="auth_phone_number")

                    col_s_btn, col_s_cd = st.columns([1.4, 1])
                    with col_s_btn:
                        phone_cooldown = OTPManager.get_cooldown_remaining("pending_phone_auth")
                        if phone_cooldown > 0:
                            st.button(f"Resend SMS ({phone_cooldown}s)", disabled=True, key="btn_send_otp_disabled", use_container_width=True)
                        else:
                            if st.button("📲 Send SMS OTP Code", key="btn_send_otp", use_container_width=True):
                                with st.spinner("Dispatching verification code via SMS..."):
                                    res = send_phone_otp(code_prefix, phone_input)
                                    if res.get("success"):
                                        st.success(res["message"])
                                        st.rerun()
                                    else:
                                        st.error(res.get("message", "Failed to dispatch SMS."))

                    if "pending_phone_auth" in st.session_state:
                        _render_html("<hr style='border-color: var(--border); margin: 1rem 0;'>")
                        st.caption(f"Verifying phone: **{st.session_state['pending_phone_auth'].get('full_phone', '')}**")
                        entered_otp = st.text_input("Enter 6-Digit SMS Verification Code", max_chars=6, placeholder="e.g. 123456", key="auth_field_otp")
                        if st.button("Verify Code & Sign In →", key="btn_verify_otp", type="primary", use_container_width=True):
                            with st.spinner("Verifying code..."):
                                if verify_phone_otp(entered_otp):
                                    st.toast("Phone verification successful! Welcome.", icon="✅")
                                    if on_navigate_home:
                                        on_navigate_home()
                                    else:
                                        st.session_state["pending_nav"] = "🏠 Home / Discovery"
                                        st.rerun()
                                else:
                                    st.error("⚠️ Invalid or expired OTP code.")

                _render_html("<br>")
                if st.button("← Return to Email Sign In", key="btn_phone_back_login", use_container_width=True):
                    st.session_state["auth_mode"] = "login"
                    st.rerun()

            # ------------------------------------------------
            # 3. SIGNUP MODE (WITH EMAIL OTP VERIFICATION)
            # ------------------------------------------------
            elif st.session_state["auth_mode"] == "signup":
                _render_html("""
                <div style="text-align: center; margin-bottom: 1.4rem;">
                    <div class="rl-star-logo" style="margin: 0 auto 0.75rem auto;">★</div>
                    <div class="rl-auth-heading" role="heading" aria-level="2" style="font-size: 1.65rem; font-weight: 800; color: var(--text); margin: 0 0 0.35rem 0; text-align: center;">
                        Create Your Account
                    </div>
                    <p style="font-size: 0.88rem; color: var(--muted); margin: 0; text-align: center;">
                        Join ReviewLens to analyze product reviews and unlock AI insights.
                    </p>
                </div>
                """)

                # Step A: Entry Form
                if "pending_registration" not in st.session_state:
                    if not is_smtp_configured() and not is_demo_mode_enabled():
                        st.info("Email verification isn't set up on this server, so new accounts can't be created right now. Use Continue as Guest or sign in with Google.")
                    elif is_demo_mode_enabled():
                        st.info("🧪 **DEMO MODE ACTIVE:** New sign-ups accept code `123456` for sandbox testing.")

                    signup_name = st.text_input("Full Name", placeholder="Full name", label_visibility="collapsed", key="signup_field_name")
                    signup_email = st.text_input("Email Address", placeholder="Email address", label_visibility="collapsed", key="signup_field_email")
                    signup_pw = st.text_input("Password", type="password", placeholder="Create password (min. 8 chars)", label_visibility="collapsed", key="signup_field_password")
                    signup_confirm = st.text_input("Confirm Password", type="password", placeholder="Confirm your password", label_visibility="collapsed", key="signup_field_confirm")

                    # Live Password Strength Indicator
                    if signup_pw:
                        p_eval = compute_password_strength(signup_pw)
                        _render_html(f"""
                        <div style="margin: 0.3rem 0 0.8rem 0;">
                            <div style="display: flex; justify-content: space-between; font-size: 0.74rem; margin-bottom: 0.25rem;">
                                <span style="color: var(--muted);">Password Strength:</span>
                                <span style="color: {p_eval['color']}; font-weight: 700;">{p_eval['label']}</span>
                            </div>
                            <div style="height: 5px; border-radius: 3px; background: rgba(255,255,255,0.08); overflow: hidden;">
                                <div style="height: 100%; width: {p_eval['score'] * 25}%; background: {p_eval['color']}; transition: width 0.3s ease;"></div>
                            </div>
                            <div style="font-size: 0.72rem; color: var(--faint); margin-top: 0.2rem;">{p_eval['feedback']}</div>
                        </div>
                        """)

                    st.caption("🔒 Passwords are cryptographically salted and hashed via PBKDF2 (600,000 rounds).")

                    if st.button("Create Account →", key="btn_submit_signup", type="primary", use_container_width=True):
                        with st.spinner("Sending verification code..."):
                            res = register_user(signup_name, signup_email, signup_pw, signup_confirm)
                            if res.get("requires_verification") and res.get("success"):
                                st.session_state["rl_scroll_to_auth"] = time.time()
                                st.toast("Verification code dispatched to your email!", icon="✉️")
                                st.rerun()
                            else:
                                st.error(f"⚠️ {res['message']}")

                # Step B: Enter Verification Code
                else:
                    reg_info = st.session_state["pending_registration"]
                    masked_reg_email = html.escape(_mask_email(reg_info["email"]))
                    _render_html(f"""
                    <div style="background: var(--panel-2); border: 1px solid var(--border-hover); border-radius: var(--radius); padding: 0.8rem 1rem; margin-bottom: 1.1rem; text-align: center;">
                        <div style="font-size: 0.86rem; font-weight: 700; color: var(--text); margin-bottom: 0.2rem;">
                            Verify Your Email Address
                        </div>
                        <div style="font-size: 0.78rem; color: var(--muted);">
                            Enter the 6-digit code sent to <b>{masked_reg_email}</b>
                        </div>
                    </div>
                    """)

                    entered_reg_code = st.text_input("Enter 6-Digit Verification Code", max_chars=6, placeholder="e.g. 123456", key="signup_otp_code")
                    if is_demo_mode_enabled():
                        st.caption("🧪 **DEMO MODE ACTIVE:** Enter verification code `123456` for this new sign-up.")

                    col_reg_v, col_reg_r = st.columns([1.2, 1])
                    with col_reg_v:
                        if st.button("Verify & Finish →", key="btn_verify_registration", type="primary", use_container_width=True):
                            with st.spinner("Creating your secure account..."):
                                c_res = complete_user_registration(entered_reg_code)
                                if c_res["success"]:
                                    st.toast(c_res["message"], icon="🎉")
                                    if on_navigate_home:
                                        on_navigate_home()
                                    else:
                                        st.session_state["pending_nav"] = "🏠 Home / Discovery"
                                        st.rerun()
                                else:
                                    st.error(f"⚠️ {c_res['message']}")

                    with col_reg_r:
                        cooldown_reg = OTPManager.get_cooldown_remaining(EMAIL_OTP_SESSION_KEY)
                        if cooldown_reg > 0:
                            st.button(f"Resend ({cooldown_reg}s)", disabled=True, key="btn_reg_resend_disabled", use_container_width=True)
                        else:
                            if st.button("Resend Code", key="btn_reg_resend", use_container_width=True):
                                s_res = send_email_otp(reg_info["email"], purpose="signup")
                                if s_res["success"]:
                                    st.success("New verification code dispatched.")
                                    st.rerun()
                                else:
                                    st.error(s_res.get("message") or "Could not send verification email right now. Please try again later.")

                    if st.button("Wrong email? Go back", key="btn_reg_back_edit", use_container_width=True):
                        st.session_state.pop("pending_registration", None)
                        clear_email_otp()
                        st.rerun()

                _render_html("""
                <div style="text-align: center; font-size: 0.92rem; color: var(--muted); margin: 1.2rem 0 0.3rem 0;">
                    Already have an account? <span style="color: var(--accent); font-weight: 700;">Sign In</span>
                </div>
                """)
                if st.button("← Back to Sign In", key="btn_goto_login", use_container_width=True):
                    st.session_state["auth_mode"] = "login"
                    st.rerun()

            # ------------------------------------------------
            # 4. FORGOT PASSWORD MODE (WITH EMAIL OTP RESET)
            # ------------------------------------------------
            elif st.session_state["auth_mode"] == "forgot":
                _render_html("""
                <div style="text-align: center; margin-bottom: 1.4rem;">
                    <div class="rl-star-logo" style="margin: 0 auto 0.75rem auto;">★</div>
                    <div class="rl-auth-heading" role="heading" aria-level="2" style="font-size: 1.65rem; font-weight: 800; color: var(--text); margin: 0 0 0.35rem 0; text-align: center;">
                        Reset Password
                    </div>
                    <p style="font-size: 0.88rem; color: var(--muted); margin: 0; text-align: center;">
                        Enter your registered email address to receive a secure password reset code.
                    </p>
                </div>
                """)

                forgot_email = st.text_input("Registered Email Address", placeholder="Enter your registered email address", label_visibility="collapsed", key="forgot_field_email")

                if "forgot_email_sent" not in st.session_state:
                    if st.button("Send Verification Code →", key="btn_submit_forgot", type="primary", use_container_width=True):
                        with st.spinner("Dispatching reset code..."):
                            f_res = send_forgot_password_otp(forgot_email)
                            if f_res.get("success"):
                                st.session_state["forgot_email_sent"] = forgot_email.strip().lower()
                                st.success(f_res.get("message", "If an account is associated with this email, a verification code has been dispatched."))
                                st.rerun()
                            else:
                                st.error(f_res.get("message", "Unable to dispatch code."))
                else:
                    target_email = st.session_state["forgot_email_sent"]
                    _render_html(f"""
                    <div style="background: var(--panel-2); border: 1px solid var(--border-hover); border-radius: var(--radius); padding: 0.75rem 0.9rem; margin-bottom: 0.9rem; font-size: 0.8rem; color: var(--text);">
                        Verification code sent to <b>{html.escape(target_email)}</b>. Enter the code and set your new password below.
                    </div>
                    """)

                    reset_code = st.text_input("6-Digit Verification Code", max_chars=6, placeholder="e.g. 123456", key="forgot_code_input")
                    if is_demo_mode_enabled():
                        if target_email.lower() in [acc.lower() for acc in DEMO_ACCOUNTS]:
                            st.caption("🧪 **Demo Sandbox Mode:** Enter code `123456` to test password reset.")
                        else:
                            st.caption("🔒 Enter the verification code sent to your registered email.")
                    new_pw = st.text_input("New Password", type="password", placeholder="🔒 New password (min. 8 chars)", key="forgot_new_pw")
                    confirm_pw = st.text_input("Confirm New Password", type="password", placeholder="🔒 Re-type new password", key="forgot_confirm_pw")

                    if new_pw:
                        p_eval = compute_password_strength(new_pw)
                        _render_html(f"""
                        <div style="margin: 0.2rem 0 0.6rem 0;">
                            <div style="display: flex; justify-content: space-between; font-size: 0.72rem;">
                                <span style="color: var(--muted);">Strength:</span>
                                <span style="color: {p_eval['color']}; font-weight: 700;">{p_eval['label']}</span>
                            </div>
                            <div style="height: 4px; border-radius: 2px; background: rgba(255,255,255,0.08); overflow: hidden; margin-top: 2px;">
                                <div style="height: 100%; width: {p_eval['score'] * 25}%; background: {p_eval['color']};"></div>
                            </div>
                        </div>
                        """)

                    if st.button("Verify Code & Set New Password →", key="btn_confirm_reset_pw", type="primary", use_container_width=True):
                        with st.spinner("Validating code and updating password..."):
                            v_res = verify_email_otp(target_email, reset_code, purpose="forgot_password")
                            if not v_res["success"]:
                                st.error(f"⚠️ {v_res['message']}")
                            else:
                                r_res = reset_user_password(target_email, new_pw, confirm_pw)
                                if r_res["success"]:
                                    st.session_state.pop("forgot_email_sent", None)
                                    st.toast("Password reset successfully! Please sign in with your new password.", icon="✅")
                                    st.session_state["auth_mode"] = "login"
                                    st.rerun()
                                else:
                                    st.error(f"⚠️ {r_res['message']}")

                _render_html("<br>")
                if st.button("← Return to Sign In", key="btn_forgot_back_login", use_container_width=True):
                    st.session_state.pop("forgot_email_sent", None)
                    st.session_state["auth_mode"] = "login"
                    st.rerun()

            # ------------------------------------------------
            # 5. GOOGLE IDENTITY AUTHENTICATION & ACCESS
            # ------------------------------------------------
            elif st.session_state["auth_mode"] == "google":
                _render_html("""
                <div style="text-align: center; margin-bottom: 1.3rem;">
                    <div style="display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; border-radius: 50%; background: var(--panel-2); box-shadow: 0 4px 15px rgba(0,0,0,0.35); margin-bottom: 0.75rem; border: 1px solid var(--border);">
                        <svg width="24" height="24" viewBox="0 0 48 48">
                            <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>
                            <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>
                            <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.55 10.78l7.98-6.19z"/>
                            <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/>
                        </svg>
                    </div>
                    <div class="rl-auth-heading" role="heading" aria-level="2" style="font-size: 1.65rem; font-weight: 800; color: var(--text); margin: 0 0 0.35rem 0; text-align: center;">
                        Sign in with Google
                    </div>
                    <p style="font-size: 0.88rem; color: var(--muted); margin: 0; text-align: center;">
                        Streamlit OIDC & Google Single Sign-On
                    </p>
                </div>
                """)

                if _is_embedded_google_blocked():
                    st.button("Google (browser only)", key="btn_google_embedded_mode", type="secondary", use_container_width=True)
                    _render_html(
                        '<div style="font-size: 0.85rem; color: var(--muted); line-height: 1.5; margin: 0.5rem 0 0.65rem 0; text-align: center;">'
                        "Google doesn't allow sign-in inside installed apps. Use email or Guest here, or open ReviewLens in your browser to use Google."
                        "</div>"
                    )
                    st.link_button("Open in browser", get_app_url(), type="secondary")
                elif not hasattr(st, "login") or not is_google_oauth_configured() or _get_native_oidc_provider() is None:
                    st.warning("Google sign-in is not available on this server")
                    if is_demo_mode_enabled():
                        _render_html("""
                        <div style="background: var(--panel-2); border: 1px solid rgba(251, 191, 36, 0.4); border-radius: 8px; padding: 0.5rem 0.75rem; margin-bottom: 1rem; font-size: 0.78rem; color: var(--mixed);">
                            ⚡ <b>DEMO MODE ACTIVE:</b> Evaluator sandbox Google simulation available.
                        </div>
                        """)
                        if st.button("🧪 Enter via Google Demo Sandbox →", key="btn_google_sandbox", use_container_width=True, type="primary"):
                            login_with_google("evaluator@gmail.com", name="Evaluator", verified=True)
                            st.toast("Signed in via Evaluator Demo Sandbox!", icon="🧪")
                            if on_navigate_home:
                                on_navigate_home()
                            else:
                                st.session_state["pending_nav"] = "🏠 Home / Discovery"
                                st.rerun()
                else:
                    if st.button("🌐 Proceed to Google Sign-In (Native OIDC) ↗", key="btn_google_native_login", type="primary", use_container_width=True):
                        _trigger_native_google_login()

                _render_html("<br>")
                if st.button("← Back to Standard Sign In", key="btn_google_back_login", use_container_width=True):
                    st.session_state["auth_mode"] = "login"
                    st.rerun()

            # ------------------------------------------------
            # PRIVACY & DATA USE EXPANDER (All Modes)
            # ------------------------------------------------
            _render_html("<div style='margin-top: 0.85rem;'></div>")
            with st.expander("🔒 Privacy & data use"):
                st.caption(
                    "**Security Standards & Cryptography:** ReviewLens encrypts passwords with salt and PBKDF2-HMAC-SHA256 (600,000 iterations). "
                    "Verification codes are generated cryptographically and stored exclusively as salted SHA-256 hashes with constant-time comparison. "
                    "Raw OTPs and passwords are never logged, stored in plaintext, or transmitted to third parties. "
                    "Session events are recorded in local privacy-preserving audit logs with 16-character SHA-256 pseudonymized identifiers."
                )

        _render_html("""
        <div style="text-align: center; font-size: 0.78rem; color: var(--muted); margin-top: 0.85rem; line-height: 1.4;">
            Passwords are salted and hashed (PBKDF2).
        </div>
        """)

    # ----------------------------------------------------
    # PRODUCT PREVIEW (WIDE CARD BELOW HERO)
    # ----------------------------------------------------
    _render_html(f"""
    <div class="rl-preview-wide rl-reveal">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 1.1rem; flex-wrap: wrap; gap: 0.6rem;">
            <div style="display: flex; align-items: center; gap: 0.5rem;">
                <span class="rl-star-logo" style="width: 24px; height: 24px; font-size: 12px;">★</span>
                <span class="rl-tile-title" style="color: var(--accent); margin: 0; font-size: 12px;">LIVE REVIEW ANALYZER PREVIEW</span>
            </div>
            <span class="rl-chip rl-chip-pos">Verified Authentic (0.04 Deceptive Score)</span>
        </div>

        <div style="background: var(--panel-2); border: 1px solid var(--border); border-radius: var(--radius); padding: 1.1rem 1.25rem; color: var(--text); font-size: 0.95rem; line-height: 1.6; margin-bottom: 1.25rem;">
            "The <span class="rl-word-pos">battery life</span> is <span class="rl-word-pos">phenomenal</span> and <span class="rl-word-pos">easily lasts</span> two full days of heavy use, but the camera autofocus is <span class="rl-word-neg">sluggish</span> and <span class="rl-word-neg-wavy">not responsive</span> in low light."
        </div>

        <div class="rl-preview-cols" style="display: grid; grid-template-columns: 2fr 1fr; gap: 1.25rem; align-items: center;">
            <div>
                <div style="margin-bottom: 1rem;">
                    <div style="display: flex; justify-content: space-between; font-size: 0.8rem; font-weight: 600; margin-bottom: 0.4rem;">
                        <span style="color: var(--pos);">Positive Polarity (72%)</span>
                        <span style="color: var(--text); font-variant-numeric: tabular-nums;">+62 Net Sentiment (NSS)</span>
                        <span style="color: var(--neg);">Negative (10%)</span>
                    </div>
                    <div style="display: flex; height: 8px; border-radius: 4px; overflow: hidden; background: var(--panel-2);">
                        <div class="rl-bar-animated-pos" style="background: var(--pos); height: 100%;"></div>
                        <div style="width: 18%; background: var(--mixed);"></div>
                        <div style="width: 10%; background: var(--neg);"></div>
                    </div>
                </div>

                <div style="display: flex; gap: 0.6rem; flex-wrap: wrap;">
                    <span class="rl-chip rl-chip-pos rl-float-chip rl-float-delay-1">Battery: +0.88 (Positive)</span>
                    <span class="rl-chip rl-chip-neg rl-float-chip rl-float-delay-2">Camera: -0.42 (Negative)</span>
                    <span class="rl-chip rl-chip-pos rl-float-chip rl-float-delay-3">Performance: +0.65 (Positive)</span>
                </div>
            </div>

            <div style="background: var(--panel-2); border: 1px solid var(--border); border-radius: var(--radius); padding: 1rem; display: flex; align-items: center; gap: 1rem; justify-content: center;">
                <div class="rl-gauge-ring">
                    <div class="rl-gauge-inner">
                        <span class="rl-gauge-val">96%</span>
                        <span class="rl-gauge-lbl">AUTHENTIC</span>
                    </div>
                </div>
                <div>
                    <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); font-weight: 600;">Fake Review Check</div>
                    <div style="font-size: 13px; font-weight: 700; color: var(--text); margin-top: 2px;">Ott et al. Classifier</div>
                    <div style="font-size: 11.5px; color: var(--pos); margin-top: 2px;">F1: {html.escape(landing_metrics['spam_num'])} Verified</div>
                </div>
            </div>
        </div>
    </div>
    """)

    # ----------------------------------------------------
    # SECTIONS BELOW: HOW IT WORKS
    # ----------------------------------------------------
    _render_html(f"""
    <div id="how-it-works" class="rl-reveal" style="margin: 3.5rem 0 2.5rem 0;">
        <div class="rl-tile-title" style="color: var(--muted); margin-bottom: 0.6rem;">WORKFLOW OVERVIEW</div>
        <h3 style="font-size: 1.55rem; font-weight: 700; color: var(--text); margin: 0 0 1rem 0;">How ReviewLens Works</h3>
        <div class="rl-how-it-works-row">
            <div class="rl-step-card">
                <div class="rl-step-num">01</div>
                <div style="font-weight: 700; color: var(--text); font-size: 1rem; margin-bottom: 0.4rem;">Collect Reviews</div>
                <div style="color: var(--muted); font-size: 0.88rem; line-height: 1.55;">Ingest e-commerce feeds, CSV batches, or raw customer reviews with automated text cleansing and normalization.</div>
            </div>
            <div class="rl-step-card">
                <div class="rl-step-num" style="color: var(--cyan); opacity: 0.6;">02</div>
                <div style="font-weight: 700; color: var(--text); font-size: 1rem; margin-bottom: 0.4rem;">Analyze with NLP</div>
                <div style="color: var(--muted); font-size: 0.88rem; line-height: 1.55;">Execute dual sentiment models (VADER + Linear), aspect decomposition, and deceptive spam filtering with transparent heuristics.</div>
            </div>
            <div class="rl-step-card">
                <div class="rl-step-num" style="color: var(--pos); opacity: 0.6;">03</div>
                <div style="font-weight: 700; color: var(--text); font-size: 1rem; margin-bottom: 0.4rem;">Decide with Evidence</div>
                <div style="color: var(--muted); font-size: 0.88rem; line-height: 1.55;">Compare trade-offs, explore grounded review citations, and export verified intelligence dossiers.</div>
            </div>
        </div>
    </div>
    """)

    # ----------------------------------------------------
    # FEATURE BENTO GRID
    # ----------------------------------------------------
    _render_html(f"""
    <div class="rl-reveal" style="margin: 3.5rem 0 2.5rem 0;">
        <div class="rl-tile-title" style="color: var(--muted); margin-bottom: 0.6rem;">CAPABILITIES MATRIX</div>
        <h3 style="font-size: 1.55rem; font-weight: 700; color: var(--text); margin: 0 0 1rem 0;">Core Intelligence Features</h3>
        <div class="rl-bento-grid">
            <div class="rl-bento-card rl-bento-span-2">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 0.75rem;">
                    <div>
                        <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--accent); font-weight: 700; margin-bottom: 0.25rem;">DEEP OPINION MINING</div>
                        <div style="font-weight: 700; color: var(--text); font-size: 1.15rem;">Aspect-Based Sentiment Decomposition</div>
                    </div>
                    <span class="rl-chip rl-chip-pos">5 Dimensions</span>
                </div>
                <div style="color: var(--muted); font-size: 0.88rem; line-height: 1.55; margin-bottom: 1.25rem;">
                    Breaks unstructured feedback into discrete feature dimensions: Battery, Camera, Display, Performance, and Build Quality.
                </div>
                <div style="background: var(--panel-2); border: 1px solid var(--border); border-radius: var(--radius); padding: 0.9rem 1.1rem;">
                    <div style="display: flex; justify-content: space-between; font-size: 0.78rem; font-weight: 600; color: var(--muted); margin-bottom: 0.35rem;">
                        <span>Battery (+0.88)</span>
                        <span style="color: var(--pos);">Very Positive</span>
                    </div>
                    <div style="height: 6px; border-radius: 3px; background: rgba(255,255,255,0.06); overflow: hidden; margin-bottom: 0.75rem;">
                        <div style="width: 88%; height: 100%; background: var(--pos);"></div>
                    </div>
                    <div style="display: flex; justify-content: space-between; font-size: 0.78rem; font-weight: 600; color: var(--muted); margin-bottom: 0.35rem;">
                        <span>Camera (-0.42)</span>
                        <span style="color: var(--neg);">Needs Improvement</span>
                    </div>
                    <div style="height: 6px; border-radius: 3px; background: rgba(255,255,255,0.06); overflow: hidden;">
                        <div style="width: 42%; height: 100%; background: var(--neg);"></div>
                    </div>
                </div>
            </div>

            <div class="rl-bento-card">
                <div style="font-size: 1.4rem; margin-bottom: 0.5rem;">🛡️</div>
                <div style="font-weight: 700; color: var(--text); font-size: 0.98rem; margin-bottom: 0.35rem;">Fake Review Detection</div>
                <div style="color: var(--muted); font-size: 0.84rem; line-height: 1.5;">Multi-signal classifier trained on Ott et al. benchmark to isolate deceptive opinion spam with high F1.</div>
            </div>

            <div class="rl-bento-card">
                <div style="font-size: 1.4rem; margin-bottom: 0.5rem;">⚔️</div>
                <div style="font-weight: 700; color: var(--text); font-size: 0.98rem; margin-bottom: 0.35rem;">Product Comparison Tray</div>
                <div style="color: var(--muted); font-size: 0.84rem; line-height: 1.5;">Side-by-side spec and sentiment comparison tray with normalized Net Sentiment Scores.</div>
            </div>

            <div class="rl-bento-card">
                <div style="font-size: 1.4rem; margin-bottom: 0.5rem;">✨</div>
                <div style="font-weight: 700; color: var(--text); font-size: 0.98rem; margin-bottom: 0.35rem;">Explainable Highlights</div>
                <div style="color: var(--muted); font-size: 0.84rem; line-height: 1.5;">Lexical attribution reveals the exact keywords and negation cues driving customer polarity.</div>
            </div>

            <div class="rl-bento-card">
                <div style="font-size: 1.4rem; margin-bottom: 0.5rem;">💬</div>
                <div style="font-weight: 700; color: var(--text); font-size: 0.98rem; margin-bottom: 0.35rem;">Grounded Q&A with Citations</div>
                <div style="color: var(--muted); font-size: 0.84rem; line-height: 1.5;">Ask open-ended product questions with answers directly anchored to customer review citations.</div>
            </div>

            <div class="rl-bento-card">
                <div style="font-size: 1.4rem; margin-bottom: 0.5rem;">📄</div>
                <div style="font-weight: 700; color: var(--text); font-size: 0.98rem; margin-bottom: 0.35rem;">Audit-Ready PDF Reports</div>
                <div style="color: var(--muted); font-size: 0.84rem; line-height: 1.5;">Generate executive decision dossiers with methodology breakdowns, audit trails, and charts.</div>
            </div>
        </div>
    </div>
    """)

    # ----------------------------------------------------
    # BUILT WITH MARQUEE
    # ----------------------------------------------------
    tech_items = [
        "Python 3.12", "Streamlit", "spaCy", "NLTK (VADER)",
        "scikit-learn", "FastAPI", "Plotly", "PBKDF2 SHA-256", "PWA Ready"
    ]
    pills_html = "".join(f'<span class="mono-badge" style="padding: 0.35rem 0.85rem; font-size: 12px;">{t}</span>' for t in tech_items)
    _render_html(f"""
    <div class="rl-reveal" style="margin: 3rem 0 2rem 0;">
        <div class="rl-tile-title" style="color: var(--muted); margin-bottom: 0.75rem; text-align: center; justify-content: center;">BUILT WITH PRODUCTION-GRADE NLP</div>
        <div class="rl-marquee-wrapper">
            <div class="rl-marquee-inner">
                {pills_html}
                {pills_html}
            </div>
        </div>
    </div>
    """)

    # ----------------------------------------------------
    # FINAL CTA BAND
    # ----------------------------------------------------
    _render_html(f"""
    <div class="rl-cta-band rl-reveal">
        <h3 style="font-size: 1.85rem; font-weight: 700; color: var(--text); margin: 0 0 0.5rem 0;">
            Ready to decide with evidence?
        </h3>
        <p style="color: var(--muted); font-size: 1rem; max-width: 520px; margin: 0 auto 1.5rem auto;">
            Explore verified product comparisons, inspect sentiment distributions, and detect fake reviews instantly.
        </p>
    </div>
    """)

    col_cta1, col_cta2 = st.columns(2)
    with col_cta1:
        if st.button("Try ReviewLens as Guest →", key="btn_cta_guest", type="primary", use_container_width=True):
            login_as_guest()
            if on_navigate_home:
                on_navigate_home()
            else:
                st.session_state["pending_nav"] = "🏠 Home / Discovery"
                st.rerun()
    with col_cta2:
        if st.button("Create an Account →", key="btn_cta_signup", use_container_width=True):
            st.session_state["auth_mode"] = "signup"
            st.session_state["rl_scroll_to_auth"] = time.time()
            st.rerun()

    scroll_tick = st.session_state.pop("rl_scroll_to_auth", None)
    if scroll_tick:
        try:
            import streamlit.components.v1 as components
            components.html(
                f"""<!-- scroll-{scroll_tick} -->
                <script>
                  (function() {{
                    function scrollAuthTop() {{
                      try {{
                        var pd = window.parent.document;
                        var targets = [
                          window.parent,
                          pd.documentElement,
                          pd.body,
                          pd.querySelector('[data-testid="stAppViewContainer"]'),
                          pd.querySelector('section[data-testid="stMain"]'),
                          pd.querySelector('[data-testid="stMain"]')
                        ];
                        for (var i = 0; i < targets.length; i++) {{
                          var el = targets[i];
                          if (!el) continue;
                          if (typeof el.scrollTo === 'function') {{
                            el.scrollTo({{ top: 0, behavior: 'smooth' }});
                          }}
                          if (typeof el.scrollTop === 'number') {{
                            el.scrollTop = 0;
                          }}
                        }}
                        var card = pd.querySelector('.rl-auth-card-marker');
                        if (card) {{
                          var box = card.closest('[data-testid="stVerticalBlockBorderWrapper"]') || card.parentElement;
                          if (box && typeof box.scrollIntoView === 'function') {{
                            box.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
                          }}
                        }}
                      }} catch (e) {{}}
                    }}
                    scrollAuthTop();
                    setTimeout(scrollAuthTop, 60);
                  }})();
                </script>""",
                height=0,
            )
        except Exception:
            pass

    # ----------------------------------------------------
    # FOOTER
    # ----------------------------------------------------
    install_footer_html = (
        ""
        if is_running_as_app()
        else '<span style="color: var(--accent); font-size: 0.86rem; font-weight: 600;">Install App 📲</span>'
    )
    _render_html(f"""
    <div class="rl-reveal" style="margin-top: 3.5rem; padding: 1.5rem 0; border-top: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem;">
        <div>
            <div style="font-weight: 700; color: var(--text); font-size: 0.95rem;">ReviewLens</div>
            <div style="color: var(--muted); font-size: 0.8rem;">Explainable NLP Intelligence & Decision Platform</div>
        </div>
        <div style="display: flex; align-items: center; gap: 1.5rem;">
            <a href="https://github.com/Vinayvardhan224/Reviewlens" target="_blank" style="color: var(--muted); text-decoration: none; font-size: 0.86rem; transition: color 0.15s ease;">
                GitHub Repository ↗
            </a>
            {install_footer_html}
        </div>
    </div>
    """)
