"""
ReviewLens Unified Secrets & Configuration Access Utility.
Provides a single, safe interface for retrieving credentials and secrets
from environment variables or Streamlit secrets without throwing exceptions.
Loading precedence:
  1. os.environ
  2. st.secrets (top-level and nested dictionary access)
  3. Default fallback value
"""

import os
try:
    import tomllib
except ImportError:
    tomllib = None
from pathlib import Path
from typing import Any, Dict, Optional

_BASE_DIR = Path(__file__).resolve().parent.parent
_CACHE_LOCK_MTIME: Dict[str, float] = {}
_ENV_CACHE: Dict[str, str] = {}
_TOML_CACHE: Dict[str, Any] = {}


def _load_dotenv_file() -> Dict[str, str]:
    global _ENV_CACHE
    env_path = _BASE_DIR / ".env"
    try:
        if not env_path.is_file():
            return {}
        mtime = env_path.stat().st_mtime
        if _CACHE_LOCK_MTIME.get("env") == mtime:
            return _ENV_CACHE
        parsed: Dict[str, str] = {}
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            val = v.strip()
            if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
                val = val[1:-1]
            if key:
                parsed[key] = val
        _ENV_CACHE = parsed
        _CACHE_LOCK_MTIME["env"] = mtime
        return parsed
    except Exception:
        return {}


def _load_secrets_toml() -> Dict[str, Any]:
    global _TOML_CACHE
    toml_path = _BASE_DIR / ".streamlit" / "secrets.toml"
    try:
        if tomllib is None or not toml_path.is_file():
            return {}
        mtime = toml_path.stat().st_mtime
        if _CACHE_LOCK_MTIME.get("toml") == mtime:
            return _TOML_CACHE
        with open(toml_path, "rb") as fh:
            parsed = tomllib.load(fh)
        _TOML_CACHE = parsed if isinstance(parsed, dict) else {}
        _CACHE_LOCK_MTIME["toml"] = mtime
        return _TOML_CACHE
    except Exception:
        return {}


def _lookup_nested(store: Any, name: str) -> Optional[str]:
    if not store:
        return None
    if name in store and store[name] is not None and store[name] != "":
        return str(store[name])
    if "." in name:
        curr: Any = store
        for part in name.split("."):
            if isinstance(curr, dict) and part in curr:
                curr = curr[part]
            elif hasattr(curr, "__getitem__") and part in curr:
                curr = curr[part]
            else:
                curr = None
                break
        if curr is not None and curr != "":
            return str(curr)
    if name.startswith("GOOGLE_") and "auth" in store and isinstance(store["auth"], dict) and "google" in store["auth"]:
        g_sec = store["auth"]["google"]
        k_map = {
            "GOOGLE_CLIENT_ID": "client_id",
            "GOOGLE_CLIENT_SECRET": "client_secret",
            "GOOGLE_REDIRECT_URI": "redirect_uri",
        }
        sub_key = k_map.get(name)
        if sub_key and sub_key in g_sec and g_sec[sub_key] != "":
            return str(g_sec[sub_key])
    return None


def get_secret(name: str, default: str = "") -> str:
    """
    Safely retrieves a configuration key or secret value.
    Checks os.environ first, then st.secrets. Never raises exceptions.
    Supports dot-notation for nested st.secrets keys (e.g., 'auth.google.client_id').
    """
    # 1. Check environment variables
    env_val = os.getenv(name)
    if env_val is not None and env_val != "":
        return env_val

    # 2. Check Streamlit secrets if running within Streamlit context
    try:
        import streamlit as st
        if hasattr(st, "secrets") and st.secrets is not None:
            found = _lookup_nested(st.secrets, name)
            if found is not None:
                return found
    except Exception:
        pass

    # 3. Check local .env and .streamlit/secrets.toml (supports standalone FastAPI/uvicorn)
    dotenv_val = _load_dotenv_file().get(name)
    if dotenv_val is not None and dotenv_val != "":
        return dotenv_val

    toml_val = _lookup_nested(_load_secrets_toml(), name)
    if toml_val is not None:
        return toml_val

    return default


def is_demo_mode_enabled() -> bool:
    """
    Checks if ReviewLens Demo Mode is explicitly enabled via REVIEWLENS_DEMO_MODE=1.
    In production, demo mode is disabled by default.
    """
    val = get_secret("REVIEWLENS_DEMO_MODE", "0").strip().lower()
    return val in ("1", "true", "yes", "on")
