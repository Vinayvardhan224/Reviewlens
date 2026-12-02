"""
Batch CSV & Excel Review Upload Analyzer Component (Tasks 1, 3, and 4).
Provides file upload (.csv, .xlsx, .xls), sheet selector, 'Use sample file' &
'Download sample file' (Sample data), non-English warning & exclusion toggle,
and 'Save this analysis' summary persistence.
"""

import html
from pathlib import Path
from typing import Any, Callable, Dict, Optional
import pandas as pd
import streamlit as st

from modules.csv_analyzer import analyze_custom_reviews_csv, decompose_review_words
from modules.spreadsheet_loader import load_reviews_table, get_excel_sheet_names
from modules.saved_analyses import build_saved_payload
from components.saved_analyses_view import render_save_analysis_control

SAMPLE_XLSX_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_reviews.xlsx"


def render_batch_upload_analyzer(
    user: Optional[Dict[str, Any]] = None,
    on_navigate: Optional[Callable[[str], None]] = None,
) -> None:
    """Render the CSV / Excel review analyzer with sample loader, non-English filter, and save button."""
    st.markdown("#### Batch Review Sentiment & ABSA Analyzer (.csv, .xlsx, .xls)")
    st.caption("Upload customer reviews (.csv, .xlsx, or .xls, up to 5,000 rows) or try the bundled Sample data workbook.")

    col_up, col_cat = st.columns([3, 1.2])
    with col_up:
        uploaded = st.file_uploader(
            "Upload Reviews (.csv, .xlsx, .xls)",
            type=["csv", "xlsx", "xls"],
            key="batch_reviews_uploader",
        )
    with col_cat:
        target_cat = st.selectbox(
            "Target Category:",
            ["Electronics", "Smartphones", "Laptops", "Headphones", "Cameras"],
            key="batch_reviews_category",
        )

    s_col1, s_col2, _ = st.columns([1.4, 1.5, 2.5])
    with s_col1:
        if st.button("Use sample file (Sample data)", key="btn_use_sample_file", use_container_width=True):
            st.session_state["batch_use_sample_active"] = True
    with s_col2:
        if SAMPLE_XLSX_PATH.exists():
            st.download_button(
                "Download sample file (.xlsx)",
                data=SAMPLE_XLSX_PATH.read_bytes(),
                file_name="sample_reviews.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="btn_download_sample_file",
                use_container_width=True,
            )

    active_source = None
    active_name = ""
    if uploaded is not None:
        st.session_state["batch_use_sample_active"] = False
        active_source = uploaded
        active_name = str(getattr(uploaded, "name", "uploaded_reviews"))
    elif st.session_state.get("batch_use_sample_active") and SAMPLE_XLSX_PATH.exists():
        active_source = SAMPLE_XLSX_PATH
        active_name = "sample_reviews.xlsx (Sample data)"

    if active_source is None:
        return

    selected_sheet = None
    try:
        sheet_names = get_excel_sheet_names(active_source, filename=active_name)
        if len(sheet_names) > 1:
            selected_sheet = st.selectbox("Select Excel Sheet:", sheet_names, key="batch_excel_sheet")
        df_loaded, load_summary = load_reviews_table(active_source, filename=active_name, sheet_name=selected_sheet)
    except ValueError as err:
        st.warning(str(err))
        return
    except Exception:
        st.warning("Could not load the uploaded file. Please verify it is a valid, unencrypted CSV or Excel file.")
        return

    include_non_en = st.checkbox(
        "Include them anyway (keep flagged non-English reviews in headline metrics)",
        value=False,
        key="batch_include_non_english",
    )

    try:
        res = analyze_custom_reviews_csv(
            df_loaded,
            category=target_cat,
            max_rows=5000,
            exclude_non_english=(not include_non_en),
        )
    except ValueError as err:
        st.warning(str(err))
        return

    non_en_cnt = int(res.get("non_english_count", 0))
    rows_skipped_total = load_summary["rows_skipped"] + (non_en_cnt if not include_non_en else 0)
    skip_notes = list(load_summary.get("skip_reasons", []))
    if non_en_cnt > 0 and not include_non_en:
        skip_notes.append(f"{non_en_cnt} flagged non-English review(s) excluded from headline metrics")

    # What we found summary
    st.info(
        f"**What we found in `{html.escape(active_name)}`:** "
        f"{load_summary['rows_read']:,} row(s) read • "
        f"{res['kpis']['total_reviews']:,} row(s) used in headline metrics • "
        f"{rows_skipped_total:,} row(s) skipped"
        + (f" ({'; '.join(skip_notes)})" if skip_notes else "")
    )
    if non_en_cnt > 0:
        status_note = "included in" if include_non_en else "excluded from"
        st.warning(
            f"{non_en_cnt} review(s) looked non-English and are currently {status_note} headline numbers. "
            "Sentiment and aspect models are built for English."
        )

    k = res["kpis"]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Reviews Used", f"{k['total_reviews']:,}")
    k2.metric("Net Sentiment Score", f"{k['nss']:+.1f}")
    k3.metric("Spam Anomaly Rate", f"{k['spam_rate_pct']:.1f}%", f"{k['spam_count']} flagged")
    k4.metric("Polarity Split", f"{k['positive_count']} Pos / {k['negative_count']} Neg", f"{k['neutral_count']} Neu")

    # Save summary only (no full CSV review text saved beyond <= 3 short quotes per side)
    ann_df = res["annotated_df"]
    pos_quotes = ann_df[ann_df["predicted_sentiment"] == "POSITIVE"]["clean_text"].head(3).tolist()
    neg_quotes = ann_df[ann_df["predicted_sentiment"] == "NEGATIVE"]["clean_text"].head(3).tolist()
    payload = build_saved_payload(
        title=f"{Path(active_name).stem} ({target_cat})",
        source_type="csv_excel",
        source=active_name,
        counts={
            "reviews": k["total_reviews"],
            "positive": k["positive_count"],
            "negative": k["negative_count"],
            "neutral": k["neutral_count"],
        },
        nss=k["nss"],
        aspects=res.get("aspects", []),
        quotes={"positive": pos_quotes, "negative": neg_quotes},
    )
    render_save_analysis_control(user, payload, key_prefix="batch_upload", on_navigate=on_navigate)

    # Lexical Drivers & Export
    d1, d2 = st.columns(2)
    with d1:
        st.markdown("##### Top Positive Drivers")
        pos_d = res["word_drivers"]["positive"]
        st.write(", ".join(f"{d['word']} ({d['count']}x)" for d in pos_d) if pos_d else "None detected")
    with d2:
        st.markdown("##### Top Negative Drivers")
        neg_d = res["word_drivers"]["negative"]
        st.write(", ".join(f"{d['word']} ({d['count']}x)" for d in neg_d) if neg_d else "None detected")

    if not ann_df.empty:
        sample_idx = 0
        sample_tokens = decompose_review_words(str(ann_df["clean_text"].iloc[sample_idx]))
        if sample_tokens:
            with st.expander("Inspect first review word-level tokens", expanded=False):
                st.write(" ".join(
                    f"`+{tok['word']}`" if tok["is_positive"] else (f"`-{tok['word']}`" if tok["is_negative"] else tok["word"])
                    for tok in sample_tokens
                ))
        st.download_button(
            "Download Annotated Results (.csv)",
            data=ann_df.to_csv(index=False).encode("utf-8"),
            file_name="reviewlens_batch_annotated.csv",
            mime="text/csv",
            key="batch_download_annotated_csv",
        )
