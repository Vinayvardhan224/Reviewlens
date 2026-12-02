"""
ReviewLens Shopper-Friendly Product Comparison View.
Presents evidence-based, side-by-side product evaluations across 2 or 3 products
from the same category with plain-language sentiment, honest verdicts, and objective specs.
"""

from typing import Dict, Any, List, Optional
import html
import re
from pathlib import Path
import streamlit as st
import pandas as pd

from modules.data_loader import (
    get_product_by_id,
    get_reviews_for_product,
    get_product_image_src,
    format_currency_inr
)
from modules.sentiment import analyze_reviews_sentiment
from modules.aspect_analysis import analyze_reviews_aspects
from modules.comparison import compare_products
from components.charts import create_multi_product_radar_chart
from components.theme import apply_glass_layout


def _render_html(html_str: str) -> None:
    """Strips line indentation so HTML blocks never render as Markdown code blocks."""
    clean = "\n".join(line.strip() for line in html_str.splitlines() if line.strip())
    st.markdown(clean, unsafe_allow_html=True)


def render_comparison_view(
    df_products: pd.DataFrame,
    compare_tray: Optional[List[str]] = None
) -> None:
    """
    Renders the unified, shopper-friendly multi-product comparison interface.
    Enforces same-category selection, supports 2 or 3 products, provides an honest verdict,
    plain-language sentiment, aspect delta bars, buyer quotes, and differing specifications.
    """
    if compare_tray is None:
        compare_tray = []

    # ---------------------------------------------------------
    # 1. CATEGORY SELECTION & SAME-CATEGORY ENFORCEMENT
    # ---------------------------------------------------------
    all_categories = sorted([c for c in df_products["category"].dropna().unique()])
    if not all_categories:
        st.error("No product categories available in the catalogue.")
        return

    # Check compare tray contents
    tray_cats = []
    for pid in compare_tray:
        p = get_product_by_id(pid)
        if p and p.get("category"):
            tray_cats.append(p["category"])

    unique_tray_cats = list(dict.fromkeys(tray_cats))

    # Refuse mixed categories with clear guidance
    if len(unique_tray_cats) > 1:
        st.warning(
            f"⚠️ **Comparison requires products from the same category.** Your comparison tray contains items spanning multiple categories: "
            f"**{', '.join(unique_tray_cats)}**. Please select a single category below to continue."
        )

    # Determine default category index
    default_cat = unique_tray_cats[0] if len(unique_tray_cats) == 1 else all_categories[0]
    cat_index = all_categories.index(default_cat) if default_cat in all_categories else 0

    col_cat, col_swap = st.columns([3, 1])
    with col_cat:
        chosen_cat = st.selectbox(
            "Select Product Category:",
            all_categories,
            index=cat_index,
            key="sel_comp_category"
        )

    # Filter products strictly within the selected category
    cat_df = df_products[df_products["category"] == chosen_cat]
    cat_pids = [p["product_id"] for _, p in cat_df.iterrows()]

    if len(cat_pids) < 2:
        st.info(f"The category '{chosen_cat}' has fewer than 2 products available for comparison.")
        return

    # ---------------------------------------------------------
    # 2. PRODUCT SELECTORS (2 OR 3 PRODUCTS)
    # ---------------------------------------------------------
    tray_in_cat = [pid for pid in compare_tray if pid in cat_pids]

    # Initialize session keys for selections if not set
    if "comp_p1" not in st.session_state or st.session_state["comp_p1"] not in cat_pids:
        st.session_state["comp_p1"] = tray_in_cat[0] if len(tray_in_cat) > 0 else cat_pids[0]

    if "comp_p2" not in st.session_state or st.session_state["comp_p2"] not in cat_pids or st.session_state["comp_p2"] == st.session_state["comp_p1"]:
        cands = [p for p in cat_pids if p != st.session_state["comp_p1"]]
        if len(tray_in_cat) > 1 and tray_in_cat[1] in cands:
            st.session_state["comp_p2"] = tray_in_cat[1]
        else:
            st.session_state["comp_p2"] = cands[0] if cands else cat_pids[0]

    if "comp_p3" not in st.session_state:
        st.session_state["comp_p3"] = "None (Compare 2)"

    # Handle swap button
    with col_swap:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        if st.session_state.get("comp_p3") == "None (Compare 2)":
            if st.button("⇄ Swap Products", help="Swap the primary and secondary product positions", use_container_width=True):
                temp = st.session_state["comp_p1"]
                st.session_state["comp_p1"] = st.session_state["comp_p2"]
                st.session_state["comp_p2"] = temp
                st.rerun()

    sel_col1, sel_col2, sel_col3 = st.columns(3)

    with sel_col1:
        p1_idx = cat_pids.index(st.session_state["comp_p1"]) if st.session_state["comp_p1"] in cat_pids else 0
        sel_p1 = st.selectbox(
            "First Product:",
            cat_pids,
            index=p1_idx,
            key="comp_p1_select",
            format_func=lambda x: get_product_by_id(x).get("product_name", x)
        )
        st.session_state["comp_p1"] = sel_p1

    with sel_col2:
        p2_cands = [p for p in cat_pids if p != sel_p1]
        p2_curr = st.session_state.get("comp_p2")
        p2_idx = p2_cands.index(p2_curr) if p2_curr in p2_cands else 0
        sel_p2 = st.selectbox(
            "Second Product:",
            p2_cands,
            index=p2_idx,
            key="comp_p2_select",
            format_func=lambda x: get_product_by_id(x).get("product_name", x)
        )
        st.session_state["comp_p2"] = sel_p2

    with sel_col3:
        p3_cands = ["None (Compare 2)"] + [p for p in cat_pids if p not in (sel_p1, sel_p2)]
        p3_curr = st.session_state.get("comp_p3")
        p3_idx = p3_cands.index(p3_curr) if p3_curr in p3_cands else 0
        sel_p3 = st.selectbox(
            "Third Product (Optional):",
            p3_cands,
            index=p3_idx,
            key="comp_p3_select",
            format_func=lambda x: "None (Compare 2)" if x == "None (Compare 2)" else get_product_by_id(x).get("product_name", x)
        )
        st.session_state["comp_p3"] = sel_p3

    # Gather selected product IDs
    selected_pids = [sel_p1, sel_p2]
    if sel_p3 != "None (Compare 2)":
        selected_pids.append(sel_p3)

    # ---------------------------------------------------------
    # 3. RUN NLP EXTRACTIONS & MULTI-PRODUCT COMPARISON
    # ---------------------------------------------------------
    product_items = []
    for pid in selected_pids:
        prod = get_product_by_id(pid)
        reviews = get_reviews_for_product(pid)
        sent = analyze_reviews_sentiment(reviews)
        asp = analyze_reviews_aspects(reviews, category=chosen_cat)

        summary = {
            "nss": sent.get("nss", 0.0),
            "csat_estimate": sent.get("csat_estimate", 0.0),
            "positive_pct": sent.get("positive_pct"),
            "negative_pct": sent.get("negative_pct"),
            "total_reviews": len(reviews),
            "aspects": asp.get("aspects", [])
        }
        product_items.append({
            "product": prod,
            "summary": summary,
            "reviews": reviews
        })

    comp_result = compare_products(product_items)

    if not comp_result.get("is_valid", False):
        st.error(comp_result.get("error", "Unable to compare products."))
        return

    verdict = comp_result["verdict"]
    aspect_section = comp_result["aspect_section"]
    specs_table = comp_result["specs_table"]
    products = comp_result["products"]
    num_prods = len(products)

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 4. VERDICT CARD (SHOPPER-FRIENDLY)
    # ---------------------------------------------------------
    is_too_close = verdict.get("is_too_close", False)
    conf_tier = verdict.get("confidence_tier", "Medium")
    conf_label = html.escape(str(verdict.get("confidence_label", "")))
    verdict_title = html.escape(str(verdict.get("title", "")))
    verdict_reason = html.escape(str(verdict.get("reason", "")))
    raw_catch = re.sub(r"^\s*the\s+catch\s*:\s*", "", str(verdict.get("the_catch", "")), flags=re.IGNORECASE)
    the_catch = html.escape(raw_catch)

    if is_too_close:
        border_color = "rgba(251, 191, 36, 0.45)"
        glow = "box-shadow: 0 4px 20px rgba(251, 191, 36, 0.12);"
        title_color = "var(--mixed)"
        badge_icon = "🤝"
        conf_chip_cls = "rl-chip-mixed"
    else:
        border_color = "rgba(155, 92, 255, 0.45)"
        glow = "box-shadow: 0 4px 24px rgba(155, 92, 255, 0.18);"
        title_color = "var(--accent)"
        badge_icon = "🏆"
        conf_chip_cls = "rl-chip-pos" if conf_tier == "High" else "rl-chip-neutral"

    beam_cls = "" if is_too_close else " rl-beam"
    st.markdown(f"""
    <div class="rl-glass{beam_cls}" style="border: 1px solid {border_color}; {glow} padding: 1.4rem; border-radius: 14px; margin-bottom: 1.5rem;">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.6rem; margin-bottom: 0.6rem;">
            <div style="font-size: 1.35rem; font-weight: 800; color: {title_color}; display: flex; align-items: center; gap: 0.5rem;">
                <span>{badge_icon}</span>
                <span>{verdict_title}</span>
            </div>
            <span class="rl-chip {conf_chip_cls}" style="font-size: 0.78rem;">{conf_label}</span>
        </div>
        <p style="margin: 0 0 0.75rem 0; font-size: 0.96rem; color: var(--text); line-height: 1.55;">
            {verdict_reason}
        </p>
        <div style="background: rgba(155, 92, 255, 0.08); border-left: 3px solid {title_color}; padding: 0.65rem 0.95rem; border-radius: 6px; font-size: 0.88rem; color: var(--text); line-height: 1.45;">
            <strong>⚠️ The Catch:</strong> {the_catch}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 5. PRODUCT HEADER CARDS (PHOTO, PRICE, RATING, REVIEWS, SCORE)
    # ---------------------------------------------------------
    st.markdown("### 🏷️ **Products in Comparison**")
    header_cols = st.columns(num_prods)

    for idx, col in enumerate(header_cols):
        p_info = products[idx]
        raw_prod = product_items[idx]["product"]

        # Resolve photo
        img_src = get_product_image_src(raw_prod)

        esc_name = html.escape(str(p_info["product_name"]))
        esc_brand = html.escape(str(p_info["brand"]))
        formatted_price = format_currency_inr(p_info["price"])
        rating_val = p_info["rating"]
        rev_count = p_info["total_reviews"]
        sent_label = html.escape(str(p_info["sentiment_label"]))
        score_plain = html.escape(str(p_info["score_plain"]))

        # Sentiment label tone
        if "overwhelmingly positive" in sent_label.lower():
            sent_cls = "rl-chip-pos"
        elif "mostly positive" in sent_label.lower():
            sent_cls = "rl-chip-pos"
        elif "negative" in sent_label.lower():
            sent_cls = "rl-chip-neg"
        else:
            sent_cls = "rl-chip-mixed"

        with col:
            st.markdown(f"""
            <div class="rl-glass" style="padding: 1.1rem; border-radius: 12px; height: 100%; display: flex; flex-direction: column; justify-content: space-between; margin-bottom: 1rem;">
                <div>
                    <div style="height: 170px; overflow: hidden; border-radius: 8px; margin-bottom: 0.85rem; background: var(--panel-2); border: 1px solid var(--border); display: flex; align-items: center; justify-content: center;">
                        <img src="{img_src}" style="max-height: 100%; max-width: 100%; object-fit: contain; border-radius: 6px;" alt="{esc_name}" />
                    </div>
                    <div style="font-size: 0.74rem; font-weight: 700; color: var(--accent); text-transform: uppercase; margin-bottom: 0.25rem;">
                        {esc_brand}
                    </div>
                    <div style="font-weight: 700; font-size: 1.05rem; color: var(--text); min-height: 2.8rem; line-height: 1.35; margin-bottom: 0.5rem; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;">
                        {esc_name}
                    </div>
                    <div style="font-size: 1.35rem; font-weight: 800; color: var(--text); margin-bottom: 0.4rem;">
                        {formatted_price}
                    </div>
                    <div style="display: flex; align-items: center; gap: 0.6rem; font-size: 0.84rem; color: var(--muted); margin-bottom: 0.8rem; flex-wrap: wrap;">
                        <span style="color: var(--mixed); font-weight: 700;">★ {rating_val:.1f}</span>
                        <span>•</span>
                        <span>{rev_count} analysed reviews</span>
                    </div>
                </div>
                <div style="border-top: 1px solid var(--border); padding-top: 0.75rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem;">
                        <span style="font-size: 0.78rem; color: var(--muted);" title="Net customer sentiment balance">Consumer Sentiment</span>
                        <span class="rl-chip {sent_cls}" style="font-size: 0.72rem;">{sent_label}</span>
                    </div>
                    <div style="font-size: 0.86rem; font-weight: 600; color: var(--text);">
                        {score_plain}
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 6. ASPECT SECTION (HORIZONTAL BARS WITH >= 3 MENTIONS RULE)
    # ---------------------------------------------------------
    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
    st.markdown("### 📊 **Customer Sentiment by Aspect**")

    summary_line = html.escape(str(aspect_section.get("summary_line", "")))
    st.markdown(f"""
    <div style="background: rgba(155, 92, 255, 0.08); border: 1px solid var(--border); border-radius: 8px; padding: 0.65rem 1rem; margin-bottom: 1.2rem; font-size: 0.9rem; color: var(--text); display: flex; align-items: center; gap: 0.5rem;">
        <span style="color: var(--accent); font-weight: 700;">🏆 Summary:</span>
        <span>{summary_line}</span>
    </div>
    """, unsafe_allow_html=True)

    aspects = aspect_section.get("aspects", [])
    if not aspects:
        st.info("No comparative aspect mentions found for the selected products.")
    else:
        for asp in aspects:
            cat_name = html.escape(str(asp["category"]))
            winner_text = html.escape(str(asp["winner"]))
            status_note = html.escape(str(asp.get("status_note", "")))

            # Winner chip
            if winner_text == "Not enough reviews":
                win_chip = '<span class="rl-chip rl-chip-neutral" style="font-size: 0.75rem;">⚪ Not enough reviews</span>'
            elif winner_text == "Tie":
                win_chip = '<span class="rl-chip rl-chip-mixed" style="font-size: 0.75rem;">🤝 Tie</span>'
            else:
                win_chip = f'<span class="rl-chip rl-chip-pos" style="font-size: 0.75rem;">🥇 {winner_text} leads</span>'

            bars_html = []
            for d in asp["per_product"]:
                prod_name = html.escape(str(d["product_name"]))
                mentions = d["mentions"]
                pos_pct = d["pos_pct"]

                if mentions < 3:
                    bars_html.append(f"""
                    <div style="margin-bottom: 0.5rem;">
                        <div style="display: flex; justify-content: space-between; font-size: 0.82rem; margin-bottom: 0.2rem; color: var(--muted);">
                            <span>{prod_name}</span>
                            <span>Not enough reviews ({mentions} mention{'s' if mentions != 1 else ''}, needs ≥ 3)</span>
                        </div>
                        <div style="background: rgba(255, 255, 255, 0.05); border-radius: 6px; height: 12px; width: 100%;"></div>
                    </div>
                    """)
                else:
                    bar_w = max(6, min(100, int(pos_pct)))
                    if pos_pct >= 70:
                        bar_col = "var(--pos)"
                    elif pos_pct >= 50:
                        bar_col = "var(--cyan)"
                    elif pos_pct >= 35:
                        bar_col = "var(--mixed)"
                    else:
                        bar_col = "var(--neg)"

                    bars_html.append(f"""
                    <div style="margin-bottom: 0.5rem;">
                        <div style="display: flex; justify-content: space-between; font-size: 0.82rem; margin-bottom: 0.2rem; color: var(--text);">
                            <span style="font-weight: 500;">{prod_name}</span>
                            <span style="color: var(--muted); font-size: 0.78rem;">{pos_pct:.0f}% positive ({mentions} mentions)</span>
                        </div>
                        <div style="background: rgba(255, 255, 255, 0.08); border-radius: 6px; height: 12px; width: 100%; overflow: hidden;">
                            <div style="background: {bar_col}; width: {bar_w}%; height: 100%; border-radius: 6px; transition: width 0.4s ease;"></div>
                        </div>
                    </div>
                    """)

            joined_bars = "".join(bars_html)
            _render_html(f"""
            <div class="rl-glass" style="padding: 0.9rem 1.1rem; border-radius: 10px; margin-bottom: 0.8rem;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.6rem; flex-wrap: wrap; gap: 0.4rem;">
                    <div style="font-weight: 700; font-size: 0.95rem; color: var(--text);">
                        {cat_name}
                        <span style="font-weight: 400; font-size: 0.76rem; color: var(--muted); margin-left: 0.4rem;">({status_note})</span>
                    </div>
                    {win_chip}
                </div>
                {joined_bars}
            </div>
            """)

    # ---------------------------------------------------------
    # 7. "WHAT REVIEWERS SAY" (DE-DUPLICATED POSITIVE & NEGATIVE QUOTES)
    # ---------------------------------------------------------
    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
    st.markdown("### 💬 **What Reviewers Say**")
    st.caption("Direct, de-duplicated reviewer clauses highlighting genuine strengths and real-world buyer complaints.")

    quote_cols = st.columns(num_prods)
    for idx, col in enumerate(quote_cols):
        p_info = products[idx]
        quotes = p_info.get("quotes", {})
        pos_q = quotes.get("positive")
        neg_q = quotes.get("negative")
        esc_name = html.escape(str(p_info["product_name"]))

        with col:
            st.markdown(f"""
            <div class="rl-glass" style="padding: 1rem; border-radius: 12px; height: 100%; margin-bottom: 1rem;">
                <div style="font-weight: 700; font-size: 0.95rem; color: var(--text); margin-bottom: 0.8rem; border-bottom: 1px solid var(--border); padding-bottom: 0.4rem;">
                    {esc_name}
                </div>
            """, unsafe_allow_html=True)

            if pos_q:
                esc_pos_text = html.escape(str(pos_q.get("text", "")))
                esc_pos_asp = html.escape(str(pos_q.get("aspect", "Overall")))
                st.markdown(f"""
                <div style="background: rgba(52, 211, 153, 0.08); border-left: 3px solid var(--pos); padding: 0.65rem 0.85rem; border-radius: 6px; margin-bottom: 0.7rem;">
                    <div style="font-size: 0.72rem; color: var(--pos); font-weight: 700; text-transform: uppercase; margin-bottom: 0.2rem;">
                        👍 What buyers praise • [{esc_pos_asp}]
                    </div>
                    <div style="font-size: 0.86rem; color: var(--text); font-style: italic; line-height: 1.4;">
                        "{esc_pos_text}"
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div style="font-size: 0.82rem; color: var(--muted); font-style: italic; margin-bottom: 0.7rem;">
                    No distinct positive clauses recorded in current review sample.
                </div>
                """, unsafe_allow_html=True)

            if neg_q:
                esc_neg_text = html.escape(str(neg_q.get("text", "")))
                esc_neg_asp = html.escape(str(neg_q.get("aspect", "Overall")))
                st.markdown(f"""
                <div style="background: rgba(248, 113, 113, 0.08); border-left: 3px solid var(--neg); padding: 0.65rem 0.85rem; border-radius: 6px;">
                    <div style="font-size: 0.72rem; color: var(--neg); font-weight: 700; text-transform: uppercase; margin-bottom: 0.2rem;">
                        👎 What buyers dislike • [{esc_neg_asp}]
                    </div>
                    <div style="font-size: 0.86rem; color: var(--text); font-style: italic; line-height: 1.4;">
                        "{esc_neg_text}"
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div style="font-size: 0.82rem; color: var(--muted); font-style: italic;">
                    No distinct critical complaints recorded in current review sample.
                </div>
                """, unsafe_allow_html=True)

            st.markdown("</div>", unsafe_allow_html=True)

    # ---------------------------------------------------------
    # 8. SPECIFICATIONS TABLE (DIFFERING SPECS + OBJECTIVE HIGHLIGHT)
    # ---------------------------------------------------------
    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
    st.markdown("### 📋 **Specifications Comparison**")

    show_all_specs = st.checkbox(
        "Show all specifications (including identical specs)",
        value=False,
        key="chk_show_all_specs"
    )

    rows_to_display = specs_table["all_rows"] if show_all_specs else specs_table["diff_rows"]

    if not rows_to_display:
        st.info("All recorded specifications are identical across these products.")
    else:
        # Build clean HTML table
        th_cells = [f'<th style="padding: 0.75rem 1rem; text-align: left; color: var(--muted); font-size: 0.82rem; text-transform: uppercase; border-bottom: 1px solid var(--border);">{html.escape(p["product_name"])}</th>' for p in products]
        header_row = f"""
        <thead>
            <tr style="background: var(--panel-2);">
                <th style="padding: 0.75rem 1rem; text-align: left; color: var(--muted); font-size: 0.82rem; text-transform: uppercase; border-bottom: 1px solid var(--border);">Specification</th>
                {''.join(th_cells)}
            </tr>
        </thead>
        """

        tbody_rows = []
        for r in rows_to_display:
            dim_name = html.escape(str(r["dimension"]))
            better_idx = r.get("better_idx")
            td_cells = []

            for idx, val in enumerate(r["values"]):
                esc_val = html.escape(str(val))
                if better_idx == idx:
                    td_content = f'<span style="background: rgba(52, 211, 153, 0.15); color: var(--pos); font-weight: 700; padding: 0.2rem 0.5rem; border-radius: 6px; display: inline-flex; align-items: center; gap: 0.3rem;">✓ {esc_val}</span>'
                else:
                    td_content = f'<span style="color: var(--text);">{esc_val}</span>'

                td_cells.append(f'<td style="padding: 0.7rem 1rem; border-bottom: 1px solid var(--border); font-size: 0.88rem;">{td_content}</td>')

            tbody_rows.append(f"""
            <tr style="transition: background 0.15s ease;">
                <td style="padding: 0.7rem 1rem; border-bottom: 1px solid var(--border); font-weight: 600; color: var(--muted); font-size: 0.86rem;">{dim_name}</td>
                {''.join(td_cells)}
            </tr>
            """)

        table_html = f"""
        <div class="rl-glass" style="border-radius: 12px; overflow-x: auto; margin-bottom: 1.5rem;">
            <table style="width: 100%; border-collapse: collapse; text-align: left;">
                {header_row}
                <tbody>
                    {''.join(tbody_rows)}
                </tbody>
            </table>
        </div>
        """
        _render_html(table_html)

    # ---------------------------------------------------------
    # 9. TECHNICAL EXPANDER (NSS, CSAT, COMPOSITE, RADAR CHART)
    # ---------------------------------------------------------
    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
    with st.expander("🔬 How this is calculated (technical)"):
        st.markdown("""
        #### **Mathematical Formulations & Methodology**

        - **Net Sentiment Score (NSS)**:
          Net Sentiment Score is the percentage of positive reviews minus the percentage of negative reviews, producing a single number from **-100 to +100** that reflects the overall customer satisfaction balance.
          $$\\text{NSS} = \\%\\text{Positive Reviews} - \\%\\text{Negative Reviews}$$

        - **Customer Satisfaction (CSAT Estimate)**:
          Estimates the proportion of customers expressing satisfied sentiment across analysed reviews.
          $$\\text{CSAT} = \\left(\\frac{\\text{Positive Reviews}}{\\text{Total Analyzed Reviews}}\\right) \\times 100\\%$$

        - **Composite Decision Score**:
          Balances catalogue rating (30%), normalized net sentiment (45%), and estimated satisfaction (25%) on a 0–100 scale.
          $$\\text{Composite} = 0.30 \\times \\left(\\frac{\\text{Rating}}{5} \\times 100\\right) + 0.45 \\times \\left(\\frac{\\text{NSS} + 100}{2}\\right) + 0.25 \\times \\text{CSAT}$$

        - **Aspect Minimum Sample Gate**:
          An aspect dimension requires at least **3 mentions per product** to be awarded as a definitive win. Aspects with fewer mentions are flagged as *'Not enough reviews'* and excluded from win totals to eliminate statistical noise.
        """)

        st.markdown("---")
        st.markdown("##### **Multi-Product Aspect Radar**")
        radar_items = [
            {"name": p["product_name"][:20], "aspects": product_items[i]["summary"]["aspects"]}
            for i, p in enumerate(products)
        ]
        fig_radar = create_multi_product_radar_chart(radar_items)
        fig_radar = apply_glass_layout(fig_radar)
        st.plotly_chart(fig_radar, use_container_width=True)

        st.markdown("##### **Raw Metric Values**")
        raw_metrics = []
        for p in products:
            raw_metrics.append({
                "Product": p["product_name"],
                "Rating (★)": f"{p['rating']:.1f} / 5.0",
                "Total Reviews": p["total_reviews"],
                "Net Sentiment Score (NSS)": f"{p['nss']:+.1f}",
                "CSAT Estimate": f"{p['csat']:.1f}%",
                "Composite Score (0-100)": f"{p['composite_score']:.1f}"
            })
        st.dataframe(pd.DataFrame(raw_metrics), use_container_width=True, hide_index=True)
