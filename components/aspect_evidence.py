"""
Aspect Evidence Expander Component for ReviewLens (Task 3).
Renders an expandable 'Evidence' drawer behind each aspect score displaying:
  - Total number of mentions
  - 'Not enough reviews' disclosure whenever mentions < 3
  - Exact review quotes (clause, review_id, date, sentiment) backing the score
"""

import html
from typing import Any, Dict, List
import streamlit as st


def render_aspect_evidence_expanders(
    aspect_list: List[Dict[str, Any]],
    key_prefix: str = "aspect",
) -> None:
    """Render an 'Evidence' expander for each aspect showing mention counts and exact clauses."""
    if not aspect_list:
        return

    for asp in aspect_list:
        cat = str(asp.get("category", "Aspect"))
        mentions = int(asp.get("mentions", 0) or 0)
        nss = asp.get("net_sentiment_score")
        nss_text = f" | NSS {nss:+.1f}" if nss is not None else ""
        label = f"Evidence — {cat} ({mentions} mentions{nss_text})"

        with st.expander(label, expanded=False):
            st.markdown(f"**Mentions:** `{mentions}`")
            if mentions < 3:
                st.caption("Not enough reviews (fewer than 3 mentions for high-confidence comparison or awards).")

            ev_rows = list(asp.get("evidence_quotes") or [])
            if not ev_rows:
                # Backward-compatible fallback when caller passes legacy quote lists only
                for q in asp.get("positive_quotes", []) or []:
                    ev_rows.append({"clause": q, "review_id": "N/A", "date": "N/A", "sentiment": "POSITIVE"})
                for q in asp.get("negative_quotes", []) or []:
                    ev_rows.append({"clause": q, "review_id": "N/A", "date": "N/A", "sentiment": "NEGATIVE"})

            if not ev_rows:
                st.caption("No extractable review clauses recorded for this aspect.")
            else:
                for ev in ev_rows:
                    clause = html.escape(str(ev.get("clause", "")))
                    rev_id = html.escape(str(ev.get("review_id", "N/A")))
                    rev_date = html.escape(str(ev.get("date", "N/A")))
                    sent = html.escape(str(ev.get("sentiment", "NEUTRAL")))
                    st.markdown(
                        f"- **[{sent}]** *\"{clause}\"* — `{rev_id}` • `{rev_date}`"
                    )
