"""
Saved Analyses Persistence Store for ReviewLens.
Stores per-user analysis summaries (up to 50 items per user, newest first) in
data/saved_analyses.json using thread-safe atomic writes (tempfile + os.replace)
and automatic corrupt-file backup recovery.
"""

from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
from typing import Any, Dict, List, Optional
import uuid

from modules.pdf_report import generate_product_pdf_report

SAVED_ANALYSES_PATH = Path(__file__).resolve().parent.parent / "data" / "saved_analyses.json"
MAX_ITEMS_PER_USER = 50
_MAX_QUOTES_PER_SIDE = 3
_MAX_QUOTE_LEN = 180
_SAVED_DB_LOCK = threading.RLock()


def _resolve_user_email(user: Optional[Dict[str, Any]]) -> str:
    """Return normalized email key for signed-in users, or raise PermissionError for guests."""
    if not user or not user.get("authenticated"):
        raise PermissionError("Sign in to save analyses.")
    if user.get("is_guest") or user.get("auth_method") == "guest":
        raise PermissionError("Guest sessions cannot save analyses. Please sign in with an account.")
    email = str(user.get("identifier") or user.get("email") or "").strip().lower()
    if not email or "@" not in email:
        raise PermissionError("A verified account email is required to save analyses.")
    return email


def is_user_allowed_to_save(user: Optional[Dict[str, Any]]) -> bool:
    """Return True only when user is an authenticated non-guest account with an email identifier."""
    try:
        _resolve_user_email(user)
        return True
    except PermissionError:
        return False


def _load_db(db_path: Optional[Path] = None) -> Dict[str, List[Dict[str, Any]]]:
    """Load saved analyses dictionary with corrupt-file backup recovery."""
    path = Path(db_path) if db_path else SAVED_ANALYSES_PATH
    with _SAVED_DB_LOCK:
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
            backup_path = path.with_name(f"{path.name}.corrupt.{datetime.now().strftime('%Y%m%d%H%M%S')}.bak")
            try:
                shutil.copy2(path, backup_path)
            except Exception:
                pass
            _save_db({}, db_path=path)
            return {}


def _save_db(db: Dict[str, List[Dict[str, Any]]], db_path: Optional[Path] = None) -> None:
    """Atomically persist saved analyses JSON using tempfile + fsync + os.replace under lock."""
    path = Path(db_path) if db_path else SAVED_ANALYSES_PATH
    with _SAVED_DB_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".saved_analyses_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                json.dump(db, tmp_file, indent=2, ensure_ascii=False)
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


def _clip_quotes(quotes: Optional[List[str]]) -> List[str]:
    """Keep at most 3 short unique evidence quotes per side (never store full CSV dumps)."""
    out: List[str] = []
    seen = set()
    for q in quotes or []:
        text = " ".join(str(q or "").split()).strip()
        if not text:
            continue
        if len(text) > _MAX_QUOTE_LEN:
            text = text[: _MAX_QUOTE_LEN - 3].rstrip() + "..."
        norm = text.lower()
        if norm not in seen:
            seen.add(norm)
            out.append(text)
        if len(out) >= _MAX_QUOTES_PER_SIDE:
            break
    return out


def build_saved_payload(
    title: str,
    source_type: str,
    source: str,
    counts: Dict[str, Any],
    nss: float,
    aspects: Optional[List[Dict[str, Any]]] = None,
    quotes: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, Any]:
    """Normalize summary payload before saving to disk."""
    clean_aspects = []
    for asp in aspects or []:
        name = asp.get("aspect") or asp.get("category") or ""
        if not name:
            continue
        mentions = int(asp.get("mentions", 0) or 0)
        raw_nss = asp.get("nss", asp.get("net_sentiment_score"))
        asp_nss = round(float(raw_nss), 1) if raw_nss is not None else None
        clean_aspects.append({"aspect": str(name), "mentions": mentions, "nss": asp_nss})

    q_dict = quotes or {}
    return {
        "title": (str(title or "").strip() or str(source or "Saved Analysis"))[:120],
        "source_type": str(source_type or "analysis"),
        "source": str(source or "ReviewLens")[:140],
        "counts": {
            "reviews": int(counts.get("reviews", 0) or 0),
            "positive": int(counts.get("positive", 0) or 0),
            "negative": int(counts.get("negative", 0) or 0),
            "neutral": int(counts.get("neutral", 0) or 0),
        },
        "nss": round(float(nss or 0.0), 1),
        "aspects": clean_aspects,
        "quotes": {
            "positive": _clip_quotes(q_dict.get("positive")),
            "negative": _clip_quotes(q_dict.get("negative")),
        },
    }


def save_analysis(
    user: Optional[Dict[str, Any]],
    payload: Dict[str, Any],
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Save a summary item for `user`, keeping newest first and enforcing 50-item cap per user."""
    email = _resolve_user_email(user)
    normalized = build_saved_payload(
        title=payload.get("title", "Untitled Analysis"),
        source_type=payload.get("source_type", "analysis"),
        source=payload.get("source", "ReviewLens"),
        counts=payload.get("counts", {}),
        nss=payload.get("nss", 0.0),
        aspects=payload.get("aspects", []),
        quotes=payload.get("quotes", {}),
    )
    record = {
        "id": f"sa_{uuid.uuid4().hex[:10]}",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        **normalized,
    }
    with _SAVED_DB_LOCK:
        db = _load_db(db_path=db_path)
        items = list(db.get(email, []))
        items.insert(0, record)
        db[email] = items[:MAX_ITEMS_PER_USER]
        _save_db(db, db_path=db_path)
    return record


def list_analyses(
    user: Optional[Dict[str, Any]],
    search_query: str = "",
    db_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Return saved analyses for `user` (newest first), optionally filtered by title."""
    try:
        email = _resolve_user_email(user)
    except PermissionError:
        return []
    db = _load_db(db_path=db_path)
    items = list(db.get(email, []))
    q = str(search_query or "").strip().lower()
    if q:
        items = [it for it in items if q in str(it.get("title", "")).lower()]
    return items


def get_analysis(
    user: Optional[Dict[str, Any]],
    item_id: str,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Return one saved analysis owned by `user` by ID, or None."""
    for item in list_analyses(user, db_path=db_path):
        if item.get("id") == item_id:
            return item
    return None


def rename_analysis(
    user: Optional[Dict[str, Any]],
    item_id: str,
    new_title: str,
    db_path: Optional[Path] = None,
) -> bool:
    """Rename a saved analysis belonging strictly to `user`."""
    email = _resolve_user_email(user)
    clean_title = str(new_title or "").strip()[:120]
    if not clean_title:
        raise ValueError("Title cannot be empty.")
    with _SAVED_DB_LOCK:
        db = _load_db(db_path=db_path)
        items = db.get(email, [])
        for item in items:
            if item.get("id") == item_id:
                item["title"] = clean_title
                _save_db(db, db_path=db_path)
                return True
    return False


def delete_analysis(
    user: Optional[Dict[str, Any]],
    item_id: str,
    db_path: Optional[Path] = None,
) -> bool:
    """Delete a saved analysis belonging strictly to `user`."""
    email = _resolve_user_email(user)
    with _SAVED_DB_LOCK:
        db = _load_db(db_path=db_path)
        items = db.get(email, [])
        new_items = [it for it in items if it.get("id") != item_id]
        if len(new_items) == len(items):
            return False
        db[email] = new_items
        _save_db(db, db_path=db_path)
    return True


def generate_saved_analysis_pdf(item: Dict[str, Any]) -> bytes:
    """Reuse modules/pdf_report.py to export an executive PDF for any saved analysis item."""
    counts = item.get("counts", {})
    total = int(counts.get("reviews", 0) or 0)
    pos = int(counts.get("positive", 0) or 0)
    csat = round((pos / max(1, total)) * 100.0, 1) if total else 0.0
    prod = {
        "product_name": item.get("title", "Saved Review Analysis"),
        "brand": item.get("source_type", "Saved Snapshot").replace("_", " ").title(),
        "category": item.get("source", "Custom Analysis"),
        "price": 0,
        "rating": 0.0,
        "review_count": total,
    }
    aspect_list = [
        {
            "category": asp.get("aspect", "Aspect"),
            "mentions": int(asp.get("mentions", 0) or 0),
            "net_sentiment_score": float(asp["nss"]) if asp.get("nss") is not None else 0.0,
            "has_evidence": asp.get("nss") is not None,
        }
        for asp in item.get("aspects", [])
    ]
    sentiment_res = {
        "total_reviews": total,
        "nss": float(item.get("nss", 0.0) or 0.0),
        "csat_estimate": csat,
    }
    quotes = item.get("quotes", {})
    top_pos_asp = next((a for a in aspect_list if a["has_evidence"] and a["net_sentiment_score"] > 0), None)
    top_neg_asp = next((a for a in aspect_list if a["has_evidence"] and a["net_sentiment_score"] < 0), None)
    exec_summary = {
        "pros": [
            {
                "aspect": top_pos_asp["category"] if top_pos_asp else "Positive Evidence",
                "nss": top_pos_asp["net_sentiment_score"] if top_pos_asp else max(0.0, sentiment_res["nss"]),
                "quote": str(q),
            }
            for q in (quotes.get("positive", []) or [])
        ],
        "cons": [
            {
                "aspect": top_neg_asp["category"] if top_neg_asp else "Negative Evidence",
                "nss": top_neg_asp["net_sentiment_score"] if top_neg_asp else min(0.0, sentiment_res["nss"]),
                "quote": str(q),
            }
            for q in (quotes.get("negative", []) or [])
        ],
    }
    return generate_product_pdf_report(
        prod=prod,
        aspect_list=aspect_list,
        sentiment_res=sentiment_res,
        exec_summary=exec_summary,
    )
