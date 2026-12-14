"""Stateless FastAPI Auth & Email OTP bridge reusing modules/auth and modules/otp_email helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import smtplib
import socket
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx

from modules.audit_logger import log_auth_event
from modules.auth import (
    PBKDF2_ITERATIONS,
    _build_member_profile,
    _get_user_record,
    _mask_email,
    _save_user_record,
    hash_password,
)
from modules.otp_email import _build_email_message, is_smtp_configured, validate_deliverable_email
from modules.otp_manager import (
    RESEND_COOLDOWN_SECONDS,
    check_and_record_dispatch,
    clear_failed_attempts,
    get_failed_attempts,
    get_target_cooldown_remaining,
    record_failed_attempt,
)
from modules.secrets_util import get_secret, is_demo_mode_enabled

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
OTP_TTL_SECONDS = 300
MAX_OTP_ATTEMPTS = 3

_AUTH_LOCK = threading.Lock()
_PENDING_SIGNUPS: Dict[str, Dict[str, Any]] = {}
_PENDING_RESETS: Dict[str, Dict[str, Any]] = {}
_PENDING_UPGRADES: Dict[str, Dict[str, Any]] = {}
_PENDING_GOOGLE_STATES: Dict[str, float] = {}
_PENDING_GOOGLE_TOKENS: Dict[str, Dict[str, Any]] = {}


def _verify_pending_challenge(store: Dict[str, Dict[str, Any]], clean_email: str, code: str) -> Optional[str]:
    """Validate and consume a pending OTP challenge; returns error message or None on success."""
    entered = re.sub(r"\s+", "", code or "")
    if not re.match(r"^\d{6}$", entered):
        return "Enter the full 6-digit numeric verification code."

    with _AUTH_LOCK:
        pending = store.get(clean_email)
        if not pending:
            return "No active verification request or it expired. Request a new code."
        if time.time() > pending["expires_at"]:
            store.pop(clean_email, None)
            return "Verification code expired (5 min limit). Please request a fresh code."
        if pending["attempts"] >= MAX_OTP_ATTEMPTS:
            store.pop(clean_email, None)
            return "Too many incorrect attempts (3 max). Request a fresh code."

        pending["attempts"] += 1
        ok = hmac.compare_digest(pending["otp_hash"], _hash_otp(pending["otp_salt"], entered))
        if not ok:
            if is_demo_mode_enabled() and entered == "123456":
                ok = True
            else:
                left = MAX_OTP_ATTEMPTS - pending["attempts"]
                if left <= 0:
                    store.pop(clean_email, None)
                    return "Too many incorrect attempts. Please request a new code."
                return f"Incorrect verification code ({left} attempt{'s' if left != 1 else ''} left)."

        store.pop(clean_email, None)
    return None


def _hash_otp(salt: str, code: str) -> str:
    return hashlib.sha256(f"{salt}:{code}".encode("utf-8")).hexdigest()


def _send_smtp_email(to_email: str, raw_code: str, purpose: str = "signup") -> bool:
    host = get_secret("SMTP_HOST", "smtp.gmail.com").strip()
    port = int(get_secret("SMTP_PORT", "465"))
    user = get_secret("SMTP_USER", "").strip()
    password = get_secret("SMTP_APP_PASSWORD", "").replace(" ", "").strip()
    if not (user and password):
        return False

    msg = _build_email_message(to_email, raw_code, purpose)
    try:
        if port == 465:
            try:
                with smtplib.SMTP_SSL(host, 465, timeout=10.0) as server:
                    server.login(user, password)
                    server.send_message(msg)
                return True
            except (smtplib.SMTPConnectError, socket.timeout, TimeoutError, OSError):
                with smtplib.SMTP(host, 587, timeout=10.0) as server:
                    server.starttls()
                    server.login(user, password)
                    server.send_message(msg)
                return True
        with smtplib.SMTP(host, port, timeout=10.0) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True
    except Exception:
        return False


def is_google_oauth_configured() -> bool:
    cid = get_secret("GOOGLE_CLIENT_ID", "").strip()
    csec = get_secret("GOOGLE_CLIENT_SECRET", "").strip()
    return bool(cid and csec)


def get_auth_capabilities() -> Dict[str, Any]:
    lan_ips = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in lan_ips:
                lan_ips.append(ip)
    except Exception:
        pass
    return {
        "smtp_configured": is_smtp_configured(),
        "demo_mode": is_demo_mode_enabled(),
        "google_oauth_configured": is_google_oauth_configured(),
        "lan_urls": [f"http://{ip}:8000" for ip in lan_ips[:3]],
    }


def v2_login(email: str, password: str) -> Dict[str, Any]:
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return {"success": False, "message": "Enter both email address and password."}

    now = time.time()
    fails, locked_until = get_failed_attempts(clean_email)
    if locked_until > now:
        remaining = int(locked_until - now)
        rem_min = max(1, (remaining + 59) // 60)
        return {
            "success": False,
            "message": f"Too many failed attempts. Try again in {rem_min} min ({remaining}s).",
        }

    record = _get_user_record(clean_email)
    if not record:
        fails, _ = record_failed_attempt(clean_email)
        log_auth_event("v2_login_fail", "email_password", clean_email, success=False, details="Account not found")
        if fails >= 5:
            return {"success": False, "message": "Too many failed attempts. Account locked for 10 minutes."}
        return {"success": False, "message": "Email or password is incorrect."}

    salt = record.get("salt", "")
    stored_hash = record.get("password_hash", "")
    iterations = int(record.get("iterations", PBKDF2_ITERATIONS))
    matched = hmac.compare_digest(stored_hash, hash_password(password, salt, iterations=iterations))

    if not matched:
        fails, _ = record_failed_attempt(clean_email)
        log_auth_event("v2_login_fail", "email_password", clean_email, success=False, details=f"Attempt {fails}/5")
        if fails >= 5:
            return {"success": False, "message": "Too many failed attempts. Account locked for 10 minutes."}
        return {"success": False, "message": "Email or password is incorrect."}

    clear_failed_attempts(clean_email)
    profile = _build_member_profile(clean_email, record, auth_method="email_password")
    log_auth_event("v2_login_ok", "email_password", clean_email, success=True)
    return {"success": True, "message": f"Welcome back, {profile['display_name']}.", "user": profile}


def v2_start_signup(
    name: str,
    email: str,
    password: str,
    confirm_password: str,
    send_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    clean_name = (name or "").strip()
    clean_email = (email or "").strip().lower()

    if not clean_name:
        return {"success": False, "message": "Please enter your full name."}
    deliverable, deliver_msg = validate_deliverable_email(
        clean_email,
        check_dns=(send_fn is None and is_smtp_configured()),
        allow_test_domains=(send_fn is not None or not is_smtp_configured()),
    )
    if not deliverable:
        return {"success": False, "message": deliver_msg or "Enter a valid email address (e.g. name@example.com)."}
    if len(password or "") < 8:
        return {"success": False, "message": "Password must be at least 8 characters long."}
    if password != confirm_password:
        return {"success": False, "message": "Passwords do not match."}
    if _get_user_record(clean_email):
        return {"success": False, "message": "An account with this email already exists. Sign in instead."}

    demo_on = is_demo_mode_enabled()
    if send_fn is None and not is_smtp_configured() and not demo_on:
        log_auth_event("v2_register_blocked", "email_otp", clean_email, success=False, details="SMTP unconfigured")
        return {
            "success": False,
            "requires_verification": False,
            "message": "Email OTP verification isn't configured on this server yet. Use Continue as Guest for instant access.",
        }

    cooldown = get_target_cooldown_remaining(clean_email)
    if cooldown > 0:
        return {
            "success": False,
            "message": f"Wait {cooldown}s before requesting another code.",
            "cooldown_seconds": cooldown,
        }

    allowed, limit_msg, _ = check_and_record_dispatch(clean_email)
    if not allowed:
        return {"success": False, "message": limit_msg, "cooldown_seconds": 60}

    pw_salt = secrets.token_hex(16)
    pw_hash = hash_password(password, pw_salt, iterations=PBKDF2_ITERATIONS)

    raw_code = f"{secrets.randbelow(1_000_000):06d}"
    otp_salt = secrets.token_hex(8)
    otp_hash = _hash_otp(otp_salt, raw_code)

    if send_fn is not None:
        sent = bool(send_fn(clean_email, raw_code))
        demo_sandbox = False
    elif is_smtp_configured():
        sent = _send_smtp_email(clean_email, raw_code, purpose="signup")
        demo_sandbox = False
        if not sent and demo_on:
            sent = True
            demo_sandbox = True
    else:
        sent = demo_on
        demo_sandbox = demo_on

    if not sent:
        return {"success": False, "message": "Could not dispatch verification email. Check network/SMTP settings or use Guest access."}

    with _AUTH_LOCK:
        _PENDING_SIGNUPS[clean_email] = {
            "name": clean_name,
            "email": clean_email,
            "salt": pw_salt,
            "password_hash": pw_hash,
            "otp_salt": otp_salt,
            "otp_hash": otp_hash,
            "expires_at": time.time() + OTP_TTL_SECONDS,
            "attempts": 0,
        }

    log_auth_event("v2_otp_sent", "email_otp", clean_email, success=True)
    return {
        "success": True,
        "requires_verification": True,
        "masked_email": _mask_email(clean_email),
        "cooldown_seconds": int(RESEND_COOLDOWN_SECONDS),
        "demo_sandbox": demo_sandbox,
        "message": f"6-digit verification code sent to {_mask_email(clean_email)}.",
    }


def v2_verify_signup(email: str, code: str) -> Dict[str, Any]:
    clean_email = (email or "").strip().lower()
    entered = re.sub(r"\s+", "", code or "")
    if not re.match(r"^\d{6}$", entered):
        return {"success": False, "message": "Enter the full 6-digit numeric verification code."}

    with _AUTH_LOCK:
        pending = _PENDING_SIGNUPS.get(clean_email)
        if not pending:
            return {"success": False, "message": "No pending registration found or it expired. Submit the form again."}
        if time.time() > pending["expires_at"]:
            _PENDING_SIGNUPS.pop(clean_email, None)
            return {"success": False, "message": "Verification code expired (5 min limit). Please sign up again."}
        if pending["attempts"] >= MAX_OTP_ATTEMPTS:
            _PENDING_SIGNUPS.pop(clean_email, None)
            return {"success": False, "message": "Too many incorrect attempts (3 max). Request a fresh code."}

        pending["attempts"] += 1
        ok = hmac.compare_digest(pending["otp_hash"], _hash_otp(pending["otp_salt"], entered))
        if not ok:
            if is_demo_mode_enabled() and entered == "123456":
                ok = True
            else:
                left = MAX_OTP_ATTEMPTS - pending["attempts"]
                if left <= 0:
                    _PENDING_SIGNUPS.pop(clean_email, None)
                    return {"success": False, "message": "Too many incorrect attempts. Please request a new code."}
                return {"success": False, "message": f"Incorrect verification code ({left} attempt{'s' if left != 1 else ''} left)."}

        _PENDING_SIGNUPS.pop(clean_email, None)

    if _get_user_record(clean_email):
        return {"success": False, "message": "Account already exists. Please sign in."}

    verified_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    member_since = time.strftime("%b %Y")
    new_record = {
        "name": pending["name"],
        "email": clean_email,
        "salt": pending["salt"],
        "password_hash": pending["password_hash"],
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
    log_auth_event("v2_register", "email_otp", clean_email, success=True)
    return {"success": True, "message": f"Account verified & created. Welcome, {pending['name']}.", "user": profile}


def v2_guest_session() -> Dict[str, Any]:
    return {
        "success": True,
        "user": {
            "display_name": "Guest Evaluator",
            "identifier": "guest@reviewlens.local",
            "tier": "Guest Session",
            "auth_method": "guest",
            "email_verified": False,
        },
    }


def v2_start_forgot_password(email: str, send_fn: Optional[Any] = None) -> Dict[str, Any]:
    """Send password-reset OTP without leaking account existence."""
    clean_email = (email or "").strip().lower()
    if not EMAIL_REGEX.match(clean_email):
        return {"success": False, "message": "Enter a valid email address."}

    uniform_msg = f"If an account exists for {_mask_email(clean_email)}, a 6-digit reset code has been dispatched."
    record = _get_user_record(clean_email)
    if not record:
        log_auth_event("v2_forgot_unknown", "email_otp", clean_email, success=True, details="Skipped SMTP")
        return {"success": True, "masked_email": _mask_email(clean_email), "cooldown_seconds": 60, "message": uniform_msg}

    demo_on = is_demo_mode_enabled()
    if send_fn is None and not is_smtp_configured() and not demo_on:
        return {
            "success": False,
            "message": "Email OTP isn't configured on this server for password resets. Use Continue as Guest.",
        }

    cooldown = get_target_cooldown_remaining(clean_email)
    if cooldown > 0:
        return {"success": False, "message": f"Wait {cooldown}s before requesting another code.", "cooldown_seconds": cooldown}

    allowed, limit_msg, _ = check_and_record_dispatch(clean_email)
    if not allowed:
        return {"success": False, "message": limit_msg, "cooldown_seconds": 60}

    raw_code = f"{secrets.randbelow(1_000_000):06d}"
    otp_salt = secrets.token_hex(8)
    otp_hash = _hash_otp(otp_salt, raw_code)

    if send_fn is not None:
        sent = bool(send_fn(clean_email, raw_code))
    elif is_smtp_configured():
        sent = _send_smtp_email(clean_email, raw_code, purpose="forgot_password")
        if not sent and demo_on:
            sent = True
    else:
        sent = demo_on

    if not sent:
        return {"success": False, "message": "Could not dispatch reset email right now."}

    with _AUTH_LOCK:
        _PENDING_RESETS[clean_email] = {
            "otp_salt": otp_salt,
            "otp_hash": otp_hash,
            "expires_at": time.time() + OTP_TTL_SECONDS,
            "attempts": 0,
        }

    log_auth_event("v2_forgot_otp_sent", "email_otp", clean_email, success=True)
    return {
        "success": True,
        "masked_email": _mask_email(clean_email),
        "cooldown_seconds": int(RESEND_COOLDOWN_SECONDS),
        "message": uniform_msg,
    }


def v2_complete_forgot_password(
    email: str,
    code: str,
    new_password: str,
    confirm_password: str,
) -> Dict[str, Any]:
    clean_email = (email or "").strip().lower()
    entered = re.sub(r"\s+", "", code or "")
    if not re.match(r"^\d{6}$", entered):
        return {"success": False, "message": "Enter the full 6-digit verification code."}
    if len(new_password or "") < 8:
        return {"success": False, "message": "New password must be at least 8 characters."}
    if new_password != confirm_password:
        return {"success": False, "message": "Passwords do not match."}

    with _AUTH_LOCK:
        pending = _PENDING_RESETS.get(clean_email)
        if not pending:
            return {"success": False, "message": "No active reset request or code expired."}
        if time.time() > pending["expires_at"]:
            _PENDING_RESETS.pop(clean_email, None)
            return {"success": False, "message": "Reset code expired. Request a fresh one."}
        if pending["attempts"] >= MAX_OTP_ATTEMPTS:
            _PENDING_RESETS.pop(clean_email, None)
            return {"success": False, "message": "Too many incorrect attempts. Request a fresh code."}

        pending["attempts"] += 1
        ok = hmac.compare_digest(pending["otp_hash"], _hash_otp(pending["otp_salt"], entered))
        if not ok:
            if is_demo_mode_enabled() and entered == "123456":
                ok = True
            else:
                left = MAX_OTP_ATTEMPTS - pending["attempts"]
                if left <= 0:
                    _PENDING_RESETS.pop(clean_email, None)
                    return {"success": False, "message": "Too many incorrect attempts. Request a new code."}
                return {"success": False, "message": f"Incorrect code ({left} attempt{'s' if left != 1 else ''} left)."}

        _PENDING_RESETS.pop(clean_email, None)

    record = _get_user_record(clean_email)
    if not record:
        return {"success": False, "message": "Account not found."}

    new_salt = secrets.token_hex(16)
    record["salt"] = new_salt
    record["password_hash"] = hash_password(new_password, new_salt, iterations=PBKDF2_ITERATIONS)
    record["iterations"] = PBKDF2_ITERATIONS
    _save_user_record(clean_email, record)
    clear_failed_attempts(clean_email)
    log_auth_event("v2_password_reset", "email_otp", clean_email, success=True)
    return {"success": True, "message": "Password updated cleanly. You can now sign in."}


def v2_start_verify_existing(email: str, send_fn: Optional[Any] = None) -> Dict[str, Any]:
    """Send a verification OTP to upgrade an unverified existing account."""
    clean_email = (email or "").strip().lower()
    deliverable, deliver_msg = validate_deliverable_email(
        clean_email,
        check_dns=(send_fn is None and is_smtp_configured()),
        allow_test_domains=(send_fn is not None or not is_smtp_configured()),
    )
    if not deliverable:
        return {"success": False, "message": deliver_msg or "Enter a valid email address."}

    record = _get_user_record(clean_email)
    if not record:
        return {"success": False, "message": "Account not found."}
    if record.get("email_verified_at"):
        profile = _build_member_profile(clean_email, record, auth_method="email_password")
        return {"success": True, "already_verified": True, "message": "Email is already verified.", "user": profile}

    demo_on = is_demo_mode_enabled()
    if send_fn is None and not is_smtp_configured() and not demo_on:
        return {
            "success": False,
            "message": "Email OTP verification isn't set up on this server yet.",
        }

    cooldown = get_target_cooldown_remaining(clean_email)
    if cooldown > 0:
        return {"success": False, "message": f"Wait {cooldown}s before requesting another code.", "cooldown_seconds": cooldown}

    allowed, limit_msg, _ = check_and_record_dispatch(clean_email)
    if not allowed:
        return {"success": False, "message": limit_msg, "cooldown_seconds": 60}

    raw_code = f"{secrets.randbelow(1_000_000):06d}"
    otp_salt = secrets.token_hex(8)
    otp_hash = _hash_otp(otp_salt, raw_code)

    if send_fn is not None:
        sent = bool(send_fn(clean_email, raw_code))
    elif is_smtp_configured():
        sent = _send_smtp_email(clean_email, raw_code, purpose="signup")
        if not sent and demo_on:
            sent = True
    else:
        sent = demo_on

    if not sent:
        return {"success": False, "message": "Could not dispatch verification email right now."}

    with _AUTH_LOCK:
        _PENDING_UPGRADES[clean_email] = {
            "otp_salt": otp_salt,
            "otp_hash": otp_hash,
            "expires_at": time.time() + OTP_TTL_SECONDS,
            "attempts": 0,
        }

    log_auth_event("v2_upgrade_otp_sent", "email_otp", clean_email, success=True)
    return {
        "success": True,
        "masked_email": _mask_email(clean_email),
        "cooldown_seconds": int(RESEND_COOLDOWN_SECONDS),
        "message": f"6-digit verification code sent to {_mask_email(clean_email)}.",
    }


def v2_complete_verify_existing(email: str, code: str) -> Dict[str, Any]:
    """Verify OTP for an existing unverified member and upgrade their record to Verified Member."""
    clean_email = (email or "").strip().lower()
    err = _verify_pending_challenge(_PENDING_UPGRADES, clean_email, code)
    if err:
        return {"success": False, "message": err}

    record = _get_user_record(clean_email)
    if not record:
        return {"success": False, "message": "Account not found."}

    verified_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    record["email_verified"] = True
    record["email_verified_at"] = verified_at
    record["tier"] = "Verified Member"
    _save_user_record(clean_email, record)
    profile = _build_member_profile(clean_email, record, auth_method="email_password")
    log_auth_event("v2_account_verified", "email_otp", clean_email, success=True)
    return {"success": True, "message": "Email verified! Account upgraded to Verified Member.", "user": profile}


def v2_google_auth_url(redirect_uri: str) -> Optional[str]:
    """Build Google OAuth 2.0 consent URL with CSRF state token."""
    client_id = get_secret("GOOGLE_CLIENT_ID", "").strip()
    client_secret = get_secret("GOOGLE_CLIENT_SECRET", "").strip()
    if not (client_id and client_secret):
        return None
    cb = get_secret("GOOGLE_REDIRECT_URI", "").strip() or redirect_uri
    state = secrets.token_urlsafe(24)
    now = time.time()
    with _AUTH_LOCK:
        for k, exp in list(_PENDING_GOOGLE_STATES.items()):
            if exp < now:
                _PENDING_GOOGLE_STATES.pop(k, None)
        _PENDING_GOOGLE_STATES[state] = now + 600.0
    params = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": cb,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    return f"https://accounts.google.com/o/oauth2/v2/auth?{params}"


def v2_google_callback(code: str, state: str, redirect_uri: str) -> Dict[str, Any]:
    """Exchange Google authorization code for verified user info and mint one-time exchange token."""
    client_id = get_secret("GOOGLE_CLIENT_ID", "").strip()
    client_secret = get_secret("GOOGLE_CLIENT_SECRET", "").strip()
    cb = get_secret("GOOGLE_REDIRECT_URI", "").strip() or redirect_uri
    if not (client_id and client_secret):
        return {"success": False, "message": "Google OAuth is not configured on this server."}

    with _AUTH_LOCK:
        exp = _PENDING_GOOGLE_STATES.pop(state or "", None)
    if not exp or exp < time.time():
        return {"success": False, "message": "Google login session expired. Please try again."}

    try:
        tok_resp = httpx.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": cb,
                "grant_type": "authorization_code",
            },
            timeout=10.0,
        )
        if tok_resp.status_code != 200:
            return {"success": False, "message": "Google token exchange failed."}
        access_token = tok_resp.json().get("access_token")
        if not access_token:
            return {"success": False, "message": "Google did not return an access token."}

        user_resp = httpx.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10.0,
        )
        if user_resp.status_code != 200:
            return {"success": False, "message": "Failed to fetch Google profile."}
        info = user_resp.json()
    except Exception:
        return {"success": False, "message": "Network error communicating with Google."}

    email = (info.get("email") or "").strip().lower()
    if not email or not info.get("email_verified", False):
        return {"success": False, "message": "Google email address must be verified."}

    name = (info.get("name") or email.split("@")[0]).strip()
    existing = _get_user_record(email) or {}
    verified_at = existing.get("email_verified_at") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    member_since = existing.get("member_since") or time.strftime("%b %Y")
    record = {
        **existing,
        "name": name,
        "email": email,
        "member_since": member_since,
        "tier": "Verified Member",
        "auth_method": "google",
        "email_verified": True,
        "email_verified_at": verified_at,
    }
    _save_user_record(email, record)
    profile = _build_member_profile(email, record, auth_method="google")
    log_auth_event("v2_google_login", "google", email, success=True)

    one_time = secrets.token_urlsafe(24)
    now = time.time()
    with _AUTH_LOCK:
        for k, item in list(_PENDING_GOOGLE_TOKENS.items()):
            if item["expires_at"] < now:
                _PENDING_GOOGLE_TOKENS.pop(k, None)
        _PENDING_GOOGLE_TOKENS[one_time] = {"user": profile, "expires_at": now + 120.0}
    return {"success": True, "exchange_token": one_time}


def v2_google_exchange(token: str) -> Dict[str, Any]:
    """Consume one-time Google OAuth token and return AuthUser profile."""
    with _AUTH_LOCK:
        entry = _PENDING_GOOGLE_TOKENS.pop((token or "").strip(), None)
    if not entry or entry["expires_at"] < time.time():
        return {"success": False, "message": "Google sign-in token expired. Please try again."}
    return {"success": True, "user": entry["user"]}


SESSION_COOKIE_NAME = "rl_v2_session"
_SESSION_SECRET_FILE = Path(__file__).resolve().parent.parent / "data" / ".session_secret"
_SESSION_SECRET_CACHE: Optional[bytes] = None


def _get_session_secret() -> bytes:
    global _SESSION_SECRET_CACHE
    if _SESSION_SECRET_CACHE is not None:
        return _SESSION_SECRET_CACHE
    cfg = get_secret("SESSION_SECRET", "").strip() or get_secret("auth.cookie_secret", "").strip()
    if len(cfg) >= 16:
        _SESSION_SECRET_CACHE = hashlib.sha256(cfg.encode("utf-8")).digest()
        return _SESSION_SECRET_CACHE
    try:
        if _SESSION_SECRET_FILE.is_file():
            raw = _SESSION_SECRET_FILE.read_text(encoding="utf-8").strip()
            if len(raw) >= 32:
                _SESSION_SECRET_CACHE = bytes.fromhex(raw[:64]) if all(c in "0123456789abcdefABCDEF" for c in raw[:64]) else hashlib.sha256(raw.encode("utf-8")).digest()
                return _SESSION_SECRET_CACHE
        _SESSION_SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        generated = secrets.token_hex(32)
        _SESSION_SECRET_FILE.write_text(generated, encoding="utf-8")
        _SESSION_SECRET_CACHE = bytes.fromhex(generated)
        return _SESSION_SECRET_CACHE
    except Exception:
        _SESSION_SECRET_CACHE = secrets.token_bytes(32)
        return _SESSION_SECRET_CACHE


def issue_session_token(user: Dict[str, Any], ttl_seconds: int = 30 * 86400) -> str:
    """Create a compact HMAC-SHA256 signed session token for HttpOnly cookie auth."""
    payload = {
        "sub": str(user.get("identifier") or "").strip().lower(),
        "display_name": str(user.get("display_name") or "Shopper"),
        "tier": str(user.get("tier") or "Guest Session"),
        "auth_method": str(user.get("auth_method") or "guest"),
        "email_verified": bool(user.get("email_verified", False)),
        "member_since": user.get("member_since"),
        "exp": int(time.time() + ttl_seconds),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_get_session_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: Optional[str]) -> Optional[Dict[str, Any]]:
    """Validate signature and expiry of an HttpOnly session token; return AuthUser dict or None."""
    if not token or "." not in token:
        return None
    try:
        b64, sig = token.strip().split(".", 1)
        expected_sig = hmac.new(_get_session_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        ident = str(payload.get("sub") or "").strip().lower()
        if not ident:
            return None
        out: Dict[str, Any] = {
            "identifier": ident,
            "display_name": payload.get("display_name") or "Shopper",
            "tier": payload.get("tier") or "Guest Session",
            "auth_method": payload.get("auth_method") or "guest",
            "email_verified": bool(payload.get("email_verified", False)),
        }
        if payload.get("member_since"):
            out["member_since"] = payload["member_since"]
        return out
    except Exception:
        return None
