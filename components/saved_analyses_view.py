"""
UI Components for Saved Analyses & Save-Analysis Controls (Task 2).
Provides:
  - render_save_analysis_control(): Save button for signed-in users or Sign-In CTA for guests.
  - render_saved_analyses_view(): Full Saved Analyses page with search, open, rename, delete, PDF export, and compare.
"""

import html
from typing import Any, Callable, Dict, List, Optional
import pandas as pd
import streamlit as st

from modules.saved_analyses import (
    is_user_allowed_to_save,
    build_saved_payload,
    save_analysis,
    list_analyses,
    rename_analysis,
    delete_analysis,
    generate_saved_analysis_pdf,
)

_LIVE_SAMPLE_REVIEWS = [
    (
        "Battery life easily lasts all day and the 120Hz OLED display is crisp, "
        "but the camera autofocus is sluggish and grainy in low light.",
        3.5,
        "Smartphones",
    ),
    (
        "Soundstage and active noise cancellation are genuinely impressive on flights, "
        "though the clamping force causes ear fatigue after an hour.",
        3.5,
        "Headphones",
    ),
    (
        "Processor speed and matte display are awesome for coding with no lag, "
        "but the cooling fans get loud under load and battery drains quickly.",
        3.5,
        "Laptops",
    ),
]


def render_try_sample_review_button() -> None:
    """Render 'Try a sample' button (Sample data) rotating 3 realistic mixed reviews."""
    c_btn, c_note = st.columns([1.4, 3.6])
    with c_btn:
        if st.button("✨ Try a sample", key="btn_live_try_sample", use_container_width=True):
            idx = int(st.session_state.get("live_sample_cycle_idx", 0)) % len(_LIVE_SAMPLE_REVIEWS)
            text, rating, cat = _LIVE_SAMPLE_REVIEWS[idx]
            st.session_state["live_sample_cycle_idx"] = (idx + 1) % len(_LIVE_SAMPLE_REVIEWS)
            st.session_state["live_sample_text"] = text
            st.session_state["live_sample_rating"] = rating
            st.session_state["live_sample_category"] = cat
            st.rerun()
    with c_note:
        st.caption("Sample data: click to rotate through 3 mixed reviews and inspect aspect highlighting immediately.")


def render_save_product_intelligence(
    user: Optional[Dict[str, Any]],
    prod: Dict[str, Any],
    sentiment_res: Dict[str, Any],
    aspect_list: List[Dict[str, Any]],
    on_navigate: Optional[Callable[[str], None]] = None,
) -> None:
    """Build summary payload for a product Review Intelligence view and render save control."""
    records = sentiment_res.get("records", []) or []
    pos_q = [r.get("review_text", "") for r in records if r.get("sentiment_label") == "POSITIVE"][:3]
    neg_q = [r.get("review_text", "") for r in records if r.get("sentiment_label") == "NEGATIVE"][:3]
    dist = sentiment_res.get("distribution", {})
    payload = build_saved_payload(
        title=f"{prod.get('product_name', 'Product')} Review Intelligence",
        source_type="product",
        source=str(prod.get("product_name", "Catalogue Product")),
        counts={
            "reviews": sentiment_res.get("total_reviews", 0),
            "positive": dist.get("Positive", 0),
            "negative": dist.get("Negative", 0),
            "neutral": dist.get("Neutral", 0),
        },
        nss=float(sentiment_res.get("nss", 0.0) or 0.0),
        aspects=aspect_list,
        quotes={"positive": pos_q, "negative": neg_q},
    )
    render_save_analysis_control(user, payload, key_prefix=f"prod_{prod.get('product_id', 'item')}", on_navigate=on_navigate)


def render_save_live_diagnostic(
    user: Optional[Dict[str, Any]],
    input_text: str,
    input_cat: str,
    diag_res: Dict[str, Any],
    on_navigate: Optional[Callable[[str], None]] = None,
) -> None:
    """Build summary payload for the last analyzed Live Review and render save control."""
    sent = diag_res.get("sentiment", {})
    label = str(sent.get("label", "NEUTRAL")).upper()
    nss = round(float(sent.get("compound", 0.0) or 0.0) * 100.0, 1)
    quotes = {
        "positive": [input_text] if label == "POSITIVE" else [],
        "negative": [input_text] if label == "NEGATIVE" else [],
    }
    payload = build_saved_payload(
        title=f"Live Review ({input_cat})",
        source_type="live_text",
        source=f"Live Analyzer ({input_cat})",
        counts={
            "reviews": 1,
            "positive": 1 if label == "POSITIVE" else 0,
            "negative": 1 if label == "NEGATIVE" else 0,
            "neutral": 1 if label == "NEUTRAL" else 0,
        },
        nss=nss,
        aspects=diag_res.get("aspects", []),
        quotes=quotes,
    )
    render_save_analysis_control(user, payload, key_prefix="live_diag", on_navigate=on_navigate)


def render_save_analysis_control(
    user: Optional[Dict[str, Any]],
    payload: Dict[str, Any],
    key_prefix: str,
    on_navigate: Optional[Callable[[str], None]] = None,
) -> None:
    """Render 'Save this analysis' for signed-in accounts or 'Sign in to save analyses' for guests."""
    if not is_user_allowed_to_save(user):
        c1, c2 = st.columns([3.5, 1.5])
        with c1:
            st.info("Sign in to save analyses to your workspace and compare runs later.")
        with c2:
            if st.button("Sign in to save analyses", key=f"btn_signin_save_{key_prefix}", use_container_width=True):
                if on_navigate:
                    on_navigate("🔐 Sign In / Profile")
        return

    c_title, c_btn = st.columns([3, 1.3])
    with c_title:
        title_val = st.text_input(
            "Save Analysis Title",
            value=str(payload.get("title", "Saved Analysis")),
            key=f"save_title_{key_prefix}",
            label_visibility="collapsed",
        )
    with c_btn:
        if st.button("💾 Save this analysis", key=f"btn_save_analysis_{key_prefix}", type="secondary", use_container_width=True):
            to_save = dict(payload)
            to_save["title"] = title_val
            saved = save_analysis(user, to_save)
            st.success(f"Saved '{saved['title']}' to Saved Analyses.")


def _pct_positive(item: Dict[str, Any]) -> float:
    counts = item.get("counts", {})
    total = int(counts.get("reviews", 0) or 0)
    pos = int(counts.get("positive", 0) or 0)
    return round((pos / max(1, total)) * 100.0, 1) if total else 0.0


def render_saved_analyses_view(
    user: Optional[Dict[str, Any]],
    on_navigate: Optional[Callable[[str], None]] = None,
) -> None:
    """Render the Saved Analyses workspace view."""
    st.caption("On the free hosting, saved items may be reset when the app restarts.")

    if not is_user_allowed_to_save(user):
        st.info("Sign in to save analyses across Review Intelligence, Live Analyzer, and batch uploads.")
        if st.button("Sign in to save analyses →", key="saved_guest_signin_btn", type="primary"):
            if on_navigate:
                on_navigate("🔐 Sign In / Profile")
        return

    search_q = st.text_input(
        "Search saved analyses by title:",
        placeholder="Filter saved analyses by title...",
        key="saved_analyses_search",
    )
    items = list_analyses(user, search_query=search_q)

    if not items:
        if search_q.strip():
            st.info(f"No saved analyses matched '{search_q.strip()}'.")
        else:
            st.info("No saved analyses yet. Save a snapshot from Review Intelligence, Live Review Analyzer, or Batch Upload.")
            if st.button("Go to Review Intelligence →", key="saved_empty_go_intel", type="primary"):
                if on_navigate:
                    on_navigate("🔍 Review Intelligence")
        return

    # Selector (newest first)
    id_list = [it["id"] for it in items]
    labels = {it["id"]: f"{it.get('title', 'Untitled')} ({it.get('created_at', '')})" for it in items}
    selected_id = st.selectbox(
        f"Saved Analyses ({len(items)}, newest first):",
        id_list,
        format_func=lambda x: labels.get(x, x),
        key="saved_selected_item_id",
    )
    selected = next((it for it in items if it["id"] == selected_id), items[0])
    counts = selected.get("counts", {})

    st.markdown(f"### {html.escape(str(selected.get('title', 'Saved Analysis')))}")
    st.caption(f"Source: **{selected.get('source', '')}** ({selected.get('source_type', '')}) • Saved: {selected.get('created_at', '')}")

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Reviews", f"{counts.get('reviews', 0):,}")
    m2.metric("Positive", f"{counts.get('positive', 0):,}")
    m3.metric("Negative", f"{counts.get('negative', 0):,}")
    m4.metric("Neutral", f"{counts.get('neutral', 0):,}")
    m5.metric("Net Sentiment (NSS)", f"{float(selected.get('nss', 0.0)):+.1f}")

    aspects = selected.get("aspects", [])
    if aspects:
        st.markdown("#### Aspect Breakdown")
        asp_df = pd.DataFrame([
            {
                "Aspect": a.get("aspect", ""),
                "Mentions": a.get("mentions", 0),
                "NSS": f"{a['nss']:+.1f}" if a.get("nss") is not None else "Insufficient data",
            }
            for a in aspects
        ])
        st.dataframe(asp_df, use_container_width=True, hide_index=True)

    quotes = selected.get("quotes", {})
    q_col1, q_col2 = st.columns(2)
    with q_col1:
        st.markdown("##### Positive Evidence Quotes")
        pos_q = quotes.get("positive", []) or []
        if pos_q:
            for q in pos_q:
                st.markdown(
                    f'<div style="background: rgba(52, 211, 153, 0.08); border-left: 3px solid var(--pos); '
                    f'padding: 0.5rem 0.75rem; border-radius: 6px; margin-bottom: 0.4rem; font-size: 0.88rem;">'
                    f'"{html.escape(str(q))}"</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.caption("No positive evidence quotes stored.")
    with q_col2:
        st.markdown("##### Negative Evidence Quotes")
        neg_q = quotes.get("negative", []) or []
        if neg_q:
            for q in neg_q:
                st.markdown(
                    f'<div style="background: rgba(248, 113, 113, 0.08); border-left: 3px solid var(--neg); '
                    f'padding: 0.5rem 0.75rem; border-radius: 6px; margin-bottom: 0.4rem; font-size: 0.88rem;">'
                    f'"{html.escape(str(q))}"</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.caption("No negative evidence quotes stored.")

    # Actions: Download PDF, Rename, Delete (with confirmation)
    st.markdown("---")
    a_col1, a_col2, a_col3 = st.columns([1.2, 2.0, 1.5])
    with a_col1:
        pdf_bytes = generate_saved_analysis_pdf(selected)
        st.download_button(
            "Download PDF",
            data=pdf_bytes,
            file_name=f"{selected['id']}_report.pdf",
            mime="application/pdf",
            key=f"saved_dl_pdf_{selected['id']}",
            use_container_width=True,
        )
    with a_col2:
        new_title = st.text_input(
            "Rename saved item",
            value=selected.get("title", ""),
            key=f"saved_rename_input_{selected['id']}",
            label_visibility="collapsed",
        )
        if st.button("Rename", key=f"saved_rename_btn_{selected['id']}", use_container_width=True):
            try:
                rename_analysis(user, selected["id"], new_title)
                st.success("Renamed analysis.")
                st.rerun()
            except Exception as exc:
                st.warning(str(exc))
    with a_col3:
        confirm_del = st.checkbox("Confirm delete", key=f"saved_confirm_del_{selected['id']}")
        if st.button("Delete", key=f"saved_del_btn_{selected['id']}", use_container_width=True):
            if confirm_del:
                delete_analysis(user, selected["id"])
                st.success("Deleted saved analysis.")
                st.rerun()
            else:
                st.warning("Tick 'Confirm delete' first.")

    # Compare with another saved item
    other_items = [it for it in items if it["id"] != selected["id"]]
    if other_items:
        st.markdown("---")
        st.markdown("#### Compare with another saved item")
        other_id = st.selectbox(
            "Choose second saved analysis:",
            [it["id"] for it in other_items],
            format_func=lambda x: labels.get(x, x),
            key="saved_compare_other_id",
        )
        other = next((it for it in other_items if it["id"] == other_id), other_items[0])
        c_left, c_right = st.columns(2)
        for col, item_ref in ((c_left, selected), (c_right, other)):
            cnt = item_ref.get("counts", {})
            top_asp = [
                f"{a.get('aspect')} ({a.get('mentions', 0)})"
                for a in sorted(item_ref.get("aspects", []), key=lambda x: x.get("mentions", 0), reverse=True)[:3]
            ]
            with col:
                st.markdown(f"**{item_ref.get('title', 'Saved Item')}**")
                st.caption(f"{item_ref.get('created_at', '')} • {item_ref.get('source', '')}")
                st.write(f"- Reviews: **{cnt.get('reviews', 0):,}**")
                st.write(f"- % Positive: **{_pct_positive(item_ref):.1f}%**")
                st.write(f"- NSS: **{float(item_ref.get('nss', 0.0)):+.1f}**")
                st.write(f"- Top aspects: {', '.join(top_asp) if top_asp else 'None'}")
