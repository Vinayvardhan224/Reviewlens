"""
Spreadsheet & CSV Upload Loader for ReviewLens.
Supports .csv, .xlsx, and .xls files cleanly without tracebacks:
  - Validates extension, empty file/sheet, missing review text column
  - Enumerates sheets for multi-sheet Excel workbooks
  - Detects corrupt or password-protected files cleanly
  - Coerces non-numeric ratings and reports skipped rows in a summary dict
"""

from typing import Dict, Any, List, Optional, Tuple
import io
from pathlib import Path
import pandas as pd

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
TEXT_COLUMN_CANDIDATES = ["review_text", "text", "Review", "review", "content", "comments", "body"]
RATING_COLUMN_CANDIDATES = ["rating", "review_rating", "stars", "score", "Rating"]
MAX_UPLOAD_BYTES = 15 * 1024 * 1024


def _extract_name_and_bytes(file_obj: Any, filename: Optional[str] = None) -> Tuple[str, bytes]:
    """Read raw bytes and resolve lowercase extension/filename from a file path or UploadedFile."""
    if isinstance(file_obj, (str, Path)):
        p = Path(file_obj)
        if not p.exists():
            raise ValueError(f"File not found: {p.name}")
        return p.name, p.read_bytes()

    name = str(filename or getattr(file_obj, "name", "upload.csv"))
    if hasattr(file_obj, "seek"):
        try:
            file_obj.seek(0)
        except Exception:
            pass
    raw = file_obj.read() if hasattr(file_obj, "read") else bytes(file_obj)
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    return name, raw


def get_excel_sheet_names(file_obj: Any, filename: Optional[str] = None) -> List[str]:
    """Return sheet names for an uploaded .xlsx/.xls workbook, raising friendly ValueError on corrupt/encrypted files."""
    name, raw = _extract_name_and_bytes(file_obj, filename=filename)
    ext = Path(name).suffix.lower()
    if not raw:
        raise ValueError("Uploaded file is empty (0 bytes).")
    if ext not in {".xlsx", ".xls"}:
        return []
    engine = "openpyxl" if ext == ".xlsx" else None
    try:
        xl = pd.ExcelFile(io.BytesIO(raw), engine=engine)
        return list(xl.sheet_names)
    except Exception as exc:
        msg = str(exc).lower()
        if "encrypt" in msg or "password" in msg:
            raise ValueError("This Excel file appears to be password-protected. Please upload an unencrypted copy.")
        raise ValueError("Could not open Excel workbook. The file may be corrupt or not a valid spreadsheet.")


def load_reviews_table(
    file_obj: Any,
    filename: Optional[str] = None,
    sheet_name: Optional[str] = None,
    max_rows: int = 5000,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Parse a .csv, .xlsx, or .xls review upload into a normalized DataFrame plus a 'what we found' summary.
    Raises ValueError with friendly user-facing messages on invalid inputs.
    """
    name, raw = _extract_name_and_bytes(file_obj, filename=filename)
    ext = Path(name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext or 'unknown'}'. Please upload a .csv, .xlsx, or .xls file.")
    if len(raw) == 0:
        raise ValueError("Uploaded file is empty (0 bytes).")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("Uploaded file exceeds the 15 MB upload limit.")

    try:
        if ext == ".csv":
            raw_df = pd.read_csv(io.BytesIO(raw))
        else:
            engine = "openpyxl" if ext == ".xlsx" else None
            target_sheet = sheet_name if sheet_name is not None else 0
            raw_df = pd.read_excel(io.BytesIO(raw), sheet_name=target_sheet, engine=engine)
    except ValueError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if "encrypt" in msg or "password" in msg:
            raise ValueError("This file appears to be password-protected. Please upload an unencrypted file.")
        if "empty" in msg or "no columns" in msg:
            raise ValueError("Uploaded file or sheet is empty.")
        raise ValueError("Could not parse uploaded file. It may be corrupt, password-protected, or malformed.")

    if raw_df is None or raw_df.empty or len(raw_df.dropna(how="all")) == 0:
        raise ValueError("Uploaded sheet or file contains no review rows.")

    rows_read = int(len(raw_df))
    text_col = next((c for c in TEXT_COLUMN_CANDIDATES if c in raw_df.columns), None)
    if text_col is None:
        raise ValueError(
            "Could not identify a review text column. "
            "Expected one of: 'review_text', 'text', 'review', 'Review', 'content', 'comments', 'body'."
        )

    df = raw_df.copy()
    valid_text_mask = df[text_col].notna() & (df[text_col].astype(str).str.strip() != "") & (df[text_col].astype(str).str.lower() != "nan")
    blank_skipped = int((~valid_text_mask).sum())
    df = df.loc[valid_text_mask].reset_index(drop=True)
    if df.empty:
        raise ValueError("All rows in the uploaded sheet had empty review text.")

    cap_skipped = 0
    if len(df) > max_rows:
        cap_skipped = int(len(df) - max_rows)
        df = df.iloc[:max_rows].copy()

    non_numeric_ratings = 0
    rating_col = next((c for c in RATING_COLUMN_CANDIDATES if c in df.columns), None)
    if rating_col:
        orig_non_null = df[rating_col].notna() & (df[rating_col].astype(str).str.strip() != "")
        coerced = pd.to_numeric(df[rating_col], errors="coerce")
        non_numeric_ratings = int((orig_non_null & coerced.isna()).sum())
        df[rating_col] = coerced

    reasons = []
    if blank_skipped:
        reasons.append(f"{blank_skipped} blank review row(s) skipped")
    if cap_skipped:
        reasons.append(f"{cap_skipped} row(s) skipped over the {max_rows:,}-row limit")
    if non_numeric_ratings:
        reasons.append(f"{non_numeric_ratings} non-numeric rating value(s) coerced/skipped from rating average")

    summary = {
        "filename": name,
        "sheet_name": sheet_name,
        "rows_read": rows_read,
        "rows_used": int(len(df)),
        "rows_skipped": blank_skipped + cap_skipped,
        "blank_rows_skipped": blank_skipped,
        "cap_rows_skipped": cap_skipped,
        "non_numeric_ratings_skipped": non_numeric_ratings,
        "skip_reasons": reasons,
    }
    return df, summary
