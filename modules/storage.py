"""
Optional storage abstraction for ReviewLens user accounts and saved analyses.
Defaults to local atomic JSON files (JsonStore) unless both SUPABASE_URL and
SUPABASE_SERVICE_KEY secrets are configured, in which case SupabaseStore uses
PostgREST over `requests` with automatic fallback to JsonStore on errors.
"""

from abc import ABC, abstractmethod
from datetime import datetime
import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import tempfile
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple
import requests

from modules.secrets_util import get_secret

DEFAULT_USERS_JSON = Path(__file__).resolve().parent.parent / "data" / "users.json"
DEFAULT_ANALYSES_JSON = Path(__file__).resolve().parent.parent / "data" / "saved_analyses.json"
DEFAULT_LOCKOUTS_JSON = Path(__file__).resolve().parent.parent / "data" / "auth_lockouts.json"

_STORAGE_LOCK = threading.RLock()
_LOGGER = logging.getLogger(__name__)
_TIMEOUT = (4.0, 6.0)
_PLACEHOLDERS = ("your-project-ref", "your-supabase", "replace-with-supabase", "xxxx-xxxx")


def _is_valid_supabase_cfg(url: str, key: str) -> bool:
    """Return True only when SUPABASE_URL and SUPABASE_SERVICE_KEY look configured and non-placeholder."""
    u = (url or "").strip()
    k = (key or "").strip()
    if not (u.startswith("https://") and len(k) >= 16):
        return False
    low = (u + " " + k).lower()
    return not any(p in low for p in _PLACEHOLDERS)


def is_supabase_configured() -> bool:
    """Return True when both SUPABASE_URL and SUPABASE_SERVICE_KEY secrets are present."""
    return _is_valid_supabase_cfg(
        get_secret("SUPABASE_URL", ""),
        get_secret("SUPABASE_SERVICE_KEY", ""),
    )


def _mark_fallback_notice() -> None:
    """Record a non-blocking session fallback notice without exposing secrets."""
    try:
        import streamlit as st
        ss = getattr(st, "session_state", None)
        if ss is not None:
            ss["rl_storage_fallback_notice"] = True
    except Exception:
        pass


def get_storage_backend_status() -> Dict[str, Any]:
    """Return active storage backend name for System Status diagnostics."""
    configured = is_supabase_configured()
    fallback = False
    try:
        import streamlit as st
        ss = getattr(st, "session_state", None)
        if ss is not None:
            fallback = bool(ss.get("rl_storage_fallback_notice", False))
    except Exception:
        pass
    if configured and not fallback:
        return {"mode": "Supabase", "configured": True, "fallback_active": False}
    if configured and fallback:
        return {"mode": "Local file (temporary)", "configured": True, "fallback_active": True}
    return {"mode": "Local file (temporary)", "configured": False, "fallback_active": False}


def _atomic_write_json(path: Path, payload: Any, prefix: str = ".rl_store_") -> None:
    """Write JSON atomically with tempfile + fsync + os.replace under lock."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with _STORAGE_LOCK:
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=prefix, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                json.dump(payload, tmp_file, indent=2, ensure_ascii=False)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_name, path)
        except Exception:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except Exception:
                    pass
            raise


class UserStore(ABC):
    """Storage contract for user accounts and password lockout counters."""

    @abstractmethod
    def get_user(self, email: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def save_user(self, email: str, record: Dict[str, Any]) -> None: ...

    @abstractmethod
    def load_all_users(self) -> Dict[str, Dict[str, Any]]: ...

    @abstractmethod
    def get_lockout(self, identifier: str) -> Tuple[int, float]: ...

    @abstractmethod
    def set_lockout(self, identifier: str, fails: int, locked_until: float) -> None: ...

    @abstractmethod
    def clear_lockout(self, identifier: str) -> None: ...


class AnalysisStore(ABC):
    """Storage contract for saved analysis summaries."""

    @abstractmethod
    def list_analyses(self, email: str) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def save_analysis(self, email: str, record: Dict[str, Any], max_items: int = 50) -> None: ...

    @abstractmethod
    def rename_analysis(self, email: str, item_id: str, new_title: str) -> bool: ...

    @abstractmethod
    def delete_analysis(self, email: str, item_id: str) -> bool: ...

    @abstractmethod
    def load_all_analyses(self) -> Dict[str, List[Dict[str, Any]]]: ...


class JsonUserStore(UserStore):
    """Default thread-safe atomic JSON store backed by data/users.json and data/auth_lockouts.json."""

    def __init__(
        self,
        users_path_getter: Optional[Callable[[], Path]] = None,
        lockouts_path_getter: Optional[Callable[[], Path]] = None,
    ) -> None:
        self._users_path_getter = users_path_getter or (lambda: DEFAULT_USERS_JSON)
        self._lockouts_path_getter = lockouts_path_getter or (lambda: DEFAULT_LOCKOUTS_JSON)

    def _users_path(self) -> Path:
        return Path(self._users_path_getter())

    def _lockouts_path(self) -> Path:
        return Path(self._lockouts_path_getter())

    @staticmethod
    def _hash_key(identifier: str) -> str:
        return hashlib.sha256((identifier or "").strip().lower().encode("utf-8")).hexdigest()[:24]

    def load_all_users(self) -> Dict[str, Dict[str, Any]]:
        path = self._users_path()
        if not path.exists():
            return {}
        with _STORAGE_LOCK:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                return data if isinstance(data, dict) else {}
            except Exception:
                return {}

    def save_all_users(self, db: Dict[str, Any]) -> None:
        _atomic_write_json(self._users_path(), db, prefix=".users_")

    def get_user(self, email: str) -> Optional[Dict[str, Any]]:
        clean = (email or "").strip().lower()
        return self.load_all_users().get(clean)

    def save_user(self, email: str, record: Dict[str, Any]) -> None:
        clean = (email or "").strip().lower()
        with _STORAGE_LOCK:
            db = self.load_all_users()
            db[clean] = dict(record)
            self.save_all_users(db)

    def _load_lockouts(self) -> Dict[str, Dict[str, Any]]:
        path = self._lockouts_path()
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_lockouts(self, data: Dict[str, Dict[str, Any]]) -> None:
        try:
            _atomic_write_json(self._lockouts_path(), data, prefix=".lockouts_")
        except Exception:
            pass

    def get_lockout(self, identifier: str) -> Tuple[int, float]:
        key = self._hash_key(identifier)
        rec = self._load_lockouts().get(key, {"fails": 0, "locked_until": 0.0})
        return int(rec.get("fails", 0) or 0), float(rec.get("locked_until", 0.0) or 0.0)

    def set_lockout(self, identifier: str, fails: int, locked_until: float) -> None:
        key = self._hash_key(identifier)
        with _STORAGE_LOCK:
            data = self._load_lockouts()
            data[key] = {"fails": int(fails), "locked_until": float(locked_until)}
            self._save_lockouts(data)

    def clear_lockout(self, identifier: str) -> None:
        key = self._hash_key(identifier)
        with _STORAGE_LOCK:
            data = self._load_lockouts()
            if key in data:
                data.pop(key, None)
                self._save_lockouts(data)


class JsonAnalysisStore(AnalysisStore):
    """Default thread-safe atomic JSON store backed by data/saved_analyses.json."""

    def __init__(self, path_getter: Optional[Callable[[], Path]] = None) -> None:
        self._path_getter = path_getter or (lambda: DEFAULT_ANALYSES_JSON)

    def _path(self) -> Path:
        return Path(self._path_getter())

    def load_all_analyses(self) -> Dict[str, List[Dict[str, Any]]]:
        path = self._path()
        with _STORAGE_LOCK:
            if not path.exists():
                return {}
            try:
                raw = path.read_text(encoding="utf-8")
                if not raw.strip():
                    return {}
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError("Top-level saved analyses JSON must be a mapping.")
                return data
            except Exception:
                backup = path.with_name(f"{path.name}.corrupt.{datetime.now().strftime('%Y%m%d%H%M%S')}.bak")
                try:
                    shutil.copy2(path, backup)
                except Exception:
                    pass
                self.save_all_analyses({})
                return {}

    def save_all_analyses(self, db: Dict[str, List[Dict[str, Any]]]) -> None:
        _atomic_write_json(self._path(), db, prefix=".saved_analyses_")

    def list_analyses(self, email: str) -> List[Dict[str, Any]]:
        clean = (email or "").strip().lower()
        return list(self.load_all_analyses().get(clean, []))

    def save_analysis(self, email: str, record: Dict[str, Any], max_items: int = 50) -> None:
        clean = (email or "").strip().lower()
        with _STORAGE_LOCK:
            db = self.load_all_analyses()
            items = list(db.get(clean, []))
            items.insert(0, dict(record))
            db[clean] = items[:max_items]
            self.save_all_analyses(db)

    def rename_analysis(self, email: str, item_id: str, new_title: str) -> bool:
        clean = (email or "").strip().lower()
        with _STORAGE_LOCK:
            db = self.load_all_analyses()
            for item in db.get(clean, []):
                if item.get("id") == item_id:
                    item["title"] = new_title
                    self.save_all_analyses(db)
                    return True
        return False

    def delete_analysis(self, email: str, item_id: str) -> bool:
        clean = (email or "").strip().lower()
        with _STORAGE_LOCK:
            db = self.load_all_analyses()
            items = db.get(clean, [])
            new_items = [it for it in items if it.get("id") != item_id]
            if len(new_items) == len(items):
                return False
            db[clean] = new_items
            self.save_all_analyses(db)
            return True


class _SupabaseClientMixin:
    """Thin PostgREST helper using requests with timeouts and secret-free error handling."""

    def __init__(self, url: str, service_key: str) -> None:
        self._base_url = url.strip().rstrip("/") + "/rest/v1"
        self._service_key = service_key.strip()

    def _headers(self, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        hdrs = {
            "apikey": self._service_key,
            "Authorization": f"Bearer {self._service_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if extra:
            hdrs.update(extra)
        return hdrs

    def _request(
        self,
        method: str,
        table: str,
        params: Optional[Dict[str, str]] = None,
        json_body: Any = None,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> requests.Response:
        resp = requests.request(
            method=method,
            url=f"{self._base_url}/{table}",
            params=params,
            json=json_body,
            headers=self._headers(extra_headers),
            timeout=_TIMEOUT,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Supabase REST returned HTTP {resp.status_code}")
        return resp


class SupabaseUserStore(_SupabaseClientMixin, UserStore):
    """Supabase PostgREST-backed user store with automatic JsonUserStore fallback."""

    def __init__(self, url: str, service_key: str, fallback: Optional[JsonUserStore] = None) -> None:
        super().__init__(url, service_key)
        self._fallback = fallback or JsonUserStore()

    @staticmethod
    def _row_to_record(row: Dict[str, Any]) -> Dict[str, Any]:
        verified_at = row.get("email_verified_at") or None
        return {
            "name": row.get("name", ""),
            "email": row.get("email", ""),
            "password_hash": row.get("password_hash", ""),
            "salt": row.get("salt", ""),
            "iterations": int(row.get("iterations", 600000) or 600000),
            "tier": row.get("tier", "Member (unverified)"),
            "auth_method": row.get("auth_method", "password"),
            "member_since": row.get("member_since", "2026"),
            "email_verified": bool(row.get("email_verified", False) and verified_at),
            "email_verified_at": verified_at,
            "created_at": row.get("created_at", ""),
            "lockout_fails": int(row.get("lockout_fails", 0) or 0),
            "locked_until": float(row.get("locked_until", 0.0) or 0.0),
        }

    @staticmethod
    def _record_to_row(email: str, record: Dict[str, Any]) -> Dict[str, Any]:
        verified_at = str(record.get("email_verified_at") or "")
        return {
            "email": email.strip().lower(),
            "name": str(record.get("name", "")),
            "password_hash": str(record.get("password_hash", "")),
            "salt": str(record.get("salt", "")),
            "iterations": int(record.get("iterations", 600000) or 600000),
            "tier": str(record.get("tier", "Member (unverified)")),
            "auth_method": str(record.get("auth_method", "password")),
            "member_since": str(record.get("member_since", "2026")),
            "email_verified": bool(record.get("email_verified", False) and verified_at),
            "email_verified_at": verified_at,
            "created_at": str(record.get("created_at", "")),
            "lockout_fails": int(record.get("lockout_fails", 0) or 0),
            "locked_until": float(record.get("locked_until", 0.0) or 0.0),
        }

    def get_user(self, email: str) -> Optional[Dict[str, Any]]:
        clean = (email or "").strip().lower()
        if not clean:
            return None
        try:
            resp = self._request("GET", "users", params={"email": f"eq.{clean}", "limit": "1"})
            rows = resp.json()
            if isinstance(rows, list) and rows:
                return self._row_to_record(rows[0])
            return None
        except Exception as exc:
            _LOGGER.warning("Supabase get_user fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            return self._fallback.get_user(clean)

    def save_user(self, email: str, record: Dict[str, Any]) -> None:
        clean = (email or "").strip().lower()
        row = self._record_to_row(clean, record)
        try:
            self._request(
                "POST",
                "users",
                params={"on_conflict": "email"},
                json_body=row,
                extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
            )
        except Exception as exc:
            _LOGGER.warning("Supabase save_user fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            self._fallback.save_user(clean, record)

    def load_all_users(self) -> Dict[str, Dict[str, Any]]:
        try:
            resp = self._request("GET", "users", params={"select": "*"})
            rows = resp.json()
            if not isinstance(rows, list):
                return {}
            return {
                str(r["email"]).strip().lower(): self._row_to_record(r)
                for r in rows
                if isinstance(r, dict) and r.get("email")
            }
        except Exception as exc:
            _LOGGER.warning("Supabase load_all_users fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            return self._fallback.load_all_users()

    def get_lockout(self, identifier: str) -> Tuple[int, float]:
        clean = (identifier or "").strip().lower()
        try:
            resp = self._request(
                "GET",
                "users",
                params={"email": f"eq.{clean}", "select": "lockout_fails,locked_until", "limit": "1"},
            )
            rows = resp.json()
            if isinstance(rows, list) and rows:
                r = rows[0]
                return int(r.get("lockout_fails", 0) or 0), float(r.get("locked_until", 0.0) or 0.0)
            return self._fallback.get_lockout(clean)
        except Exception as exc:
            _LOGGER.warning("Supabase get_lockout fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            return self._fallback.get_lockout(clean)

    def set_lockout(self, identifier: str, fails: int, locked_until: float) -> None:
        clean = (identifier or "").strip().lower()
        self._fallback.set_lockout(clean, fails, locked_until)
        try:
            self._request(
                "PATCH",
                "users",
                params={"email": f"eq.{clean}"},
                json_body={"lockout_fails": int(fails), "locked_until": float(locked_until)},
                extra_headers={"Prefer": "return=minimal"},
            )
        except Exception as exc:
            _LOGGER.warning("Supabase set_lockout fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()

    def clear_lockout(self, identifier: str) -> None:
        clean = (identifier or "").strip().lower()
        self._fallback.clear_lockout(clean)
        try:
            self._request(
                "PATCH",
                "users",
                params={"email": f"eq.{clean}"},
                json_body={"lockout_fails": 0, "locked_until": 0.0},
                extra_headers={"Prefer": "return=minimal"},
            )
        except Exception as exc:
            _LOGGER.warning("Supabase clear_lockout fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()


class SupabaseAnalysisStore(_SupabaseClientMixin, AnalysisStore):
    """Supabase PostgREST-backed saved analyses store with automatic JsonAnalysisStore fallback."""

    def __init__(self, url: str, service_key: str, fallback: Optional[JsonAnalysisStore] = None) -> None:
        super().__init__(url, service_key)
        self._fallback = fallback or JsonAnalysisStore()

    @staticmethod
    def _row_to_item(row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": row.get("id", ""),
            "title": row.get("title", "Saved Analysis"),
            "source_type": row.get("source_type", "analysis"),
            "source": row.get("source", "ReviewLens"),
            "created_at": row.get("created_at", ""),
            "counts": row.get("counts") or {},
            "nss": float(row.get("nss", 0.0) or 0.0),
            "aspects": row.get("aspects") or [],
            "quotes": row.get("quotes") or {},
        }

    @staticmethod
    def _item_to_row(email: str, record: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": str(record.get("id", "")),
            "email": email.strip().lower(),
            "title": str(record.get("title", "Saved Analysis")),
            "source_type": str(record.get("source_type", "analysis")),
            "source": str(record.get("source", "ReviewLens")),
            "created_at": str(record.get("created_at", "")),
            "counts": record.get("counts") or {},
            "nss": float(record.get("nss", 0.0) or 0.0),
            "aspects": record.get("aspects") or [],
            "quotes": record.get("quotes") or {},
        }

    def list_analyses(self, email: str) -> List[Dict[str, Any]]:
        clean = (email or "").strip().lower()
        try:
            resp = self._request(
                "GET",
                "saved_analyses",
                params={"email": f"eq.{clean}", "order": "created_at.desc"},
            )
            rows = resp.json()
            return [self._row_to_item(r) for r in rows] if isinstance(rows, list) else []
        except Exception as exc:
            _LOGGER.warning("Supabase list_analyses fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            return self._fallback.list_analyses(clean)

    def save_analysis(self, email: str, record: Dict[str, Any], max_items: int = 50) -> None:
        clean = (email or "").strip().lower()
        row = self._item_to_row(clean, record)
        try:
            self._request(
                "POST",
                "saved_analyses",
                params={"on_conflict": "id"},
                json_body=row,
                extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
            )
        except Exception as exc:
            _LOGGER.warning("Supabase save_analysis fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            self._fallback.save_analysis(clean, record, max_items=max_items)

    def rename_analysis(self, email: str, item_id: str, new_title: str) -> bool:
        clean = (email or "").strip().lower()
        try:
            resp = self._request(
                "PATCH",
                "saved_analyses",
                params={"id": f"eq.{item_id}", "email": f"eq.{clean}"},
                json_body={"title": new_title},
                extra_headers={"Prefer": "return=representation"},
            )
            rows = resp.json()
            return isinstance(rows, list) and len(rows) > 0
        except Exception as exc:
            _LOGGER.warning("Supabase rename_analysis fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            return self._fallback.rename_analysis(clean, item_id, new_title)

    def delete_analysis(self, email: str, item_id: str) -> bool:
        clean = (email or "").strip().lower()
        try:
            resp = self._request(
                "DELETE",
                "saved_analyses",
                params={"id": f"eq.{item_id}", "email": f"eq.{clean}"},
                extra_headers={"Prefer": "return=representation"},
            )
            rows = resp.json()
            return isinstance(rows, list) and len(rows) > 0
        except Exception as exc:
            _LOGGER.warning("Supabase delete_analysis fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            return self._fallback.delete_analysis(clean, item_id)

    def load_all_analyses(self) -> Dict[str, List[Dict[str, Any]]]:
        try:
            resp = self._request("GET", "saved_analyses", params={"order": "created_at.desc"})
            rows = resp.json()
            grouped: Dict[str, List[Dict[str, Any]]] = {}
            for r in rows if isinstance(rows, list) else []:
                em = str(r.get("email", "")).strip().lower()
                if em:
                    grouped.setdefault(em, []).append(self._row_to_item(r))
            return grouped
        except Exception as exc:
            _LOGGER.warning("Supabase load_all_analyses fallback (%s)", type(exc).__name__)
            _mark_fallback_notice()
            return self._fallback.load_all_analyses()


def get_user_store(
    users_path_getter: Optional[Callable[[], Path]] = None,
    lockouts_path_getter: Optional[Callable[[], Path]] = None,
) -> UserStore:
    """Select SupabaseUserStore when SUPABASE_URL + SUPABASE_SERVICE_KEY are valid, else JsonUserStore."""
    fallback = JsonUserStore(users_path_getter=users_path_getter, lockouts_path_getter=lockouts_path_getter)
    url = get_secret("SUPABASE_URL", "")
    key = get_secret("SUPABASE_SERVICE_KEY", "")
    if _is_valid_supabase_cfg(url, key):
        return SupabaseUserStore(url, key, fallback=fallback)
    return fallback


def get_analysis_store(path_getter: Optional[Callable[[], Path]] = None) -> AnalysisStore:
    """Select SupabaseAnalysisStore when SUPABASE_URL + SUPABASE_SERVICE_KEY are valid, else JsonAnalysisStore."""
    fallback = JsonAnalysisStore(path_getter=path_getter)
    url = get_secret("SUPABASE_URL", "")
    key = get_secret("SUPABASE_SERVICE_KEY", "")
    if _is_valid_supabase_cfg(url, key):
        return SupabaseAnalysisStore(url, key, fallback=fallback)
    return fallback
