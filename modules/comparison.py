"""
ReviewLens Shopper-Friendly Multi-Product Comparison Engine.
Compares specifications, customer sentiment scores, and category-specific aspect deltas
across 2 or 3 products from the same category.
Enforces:
  1. Same-category only rule.
  2. Aspect win requirement of >= 3 mentions per product (otherwise 'Not enough reviews').
  3. Honest verdict card ('Best pick' or 'Too close to call' with plain-language reason and confidence).
  4. 'The catch' disclosure showing what alternative products do better or price advantages.
  5. Plain-language sentiment labels (e.g., 'Mostly positive') without raw 'pts' jargon.
  6. De-duplicated positive and negative reviewer quotes with aspect tags.
"""

from typing import Dict, Any, List, Optional, Tuple
import re
import html


def get_plain_sentiment_label(nss: float, pos_pct: float = 0.0, neg_pct: float = 0.0) -> str:
    """
    Translates numeric Net Sentiment Score into a transparent 5-level consumer label.
    Levels:
      - Overwhelmingly positive
      - Mostly positive
      - Mixed feedback
      - Mostly negative
      - Overwhelmingly negative
    """
    if pos_pct >= 80.0 or nss >= 60.0:
        return "Overwhelmingly positive"
    if pos_pct >= 60.0 or nss >= 20.0:
        return "Mostly positive"
    if nss <= -60.0:
        return "Overwhelmingly negative"
    if nss <= -20.0:
        return "Mostly negative"
    return "Mixed feedback"


def parse_objective_spec_value(dimension: str, val_str: str) -> Optional[float]:
    """
    Extracts numeric values for objective specification ranking (lower price is better;
    higher battery, RAM, storage, camera MP, refresh rate is better).
    """
    dim_lower = dimension.lower()
    val_lower = str(val_str).lower().replace(",", "")

    # Price
    if "price" in dim_lower or "mrp" in dim_lower or "cost" in dim_lower:
        m = re.search(r'(\d+(?:\.\d+)?)', val_lower)
        if m:
            return float(m.group(1))

    # Battery (mAh)
    if "battery" in dim_lower or "capacity" in dim_lower:
        m = re.search(r'(\d+)\s*(?:mah)?', val_lower)
        if m:
            return float(m.group(1))

    # RAM (GB)
    if "ram" in dim_lower or "memory" in dim_lower:
        m = re.search(r'(\d+)\s*(?:gb)?', val_lower)
        if m:
            return float(m.group(1))

    # Storage (GB/TB)
    if "storage" in dim_lower or "rom" in dim_lower:
        if "tb" in val_lower:
            m = re.search(r'(\d+(?:\.\d+)?)\s*tb', val_lower)
            if m:
                return float(m.group(1)) * 1024.0
        m = re.search(r'(\d+)\s*(?:gb)?', val_lower)
        if m:
            return float(m.group(1))

    # Refresh rate (Hz)
    if "refresh" in dim_lower or "hz" in val_lower:
        m = re.search(r'(\d+)\s*hz', val_lower)
        if m:
            return float(m.group(1))

    # Camera (MP)
    if "camera" in dim_lower or "mp" in val_lower:
        m = re.search(r'(\d+)\s*mp', val_lower)
        if m:
            return float(m.group(1))

    return None


def is_objective_higher_better(dimension: str) -> bool:
    """Returns True if a higher numeric value is objectively superior."""
    dim_lower = dimension.lower()
    if any(k in dim_lower for k in ["price", "cost", "weight", "thickness"]):
        return False
    return True


def extract_best_quotes_for_product(
    aspects_list: List[Dict[str, Any]],
    reviews_df: Any = None
) -> Dict[str, Optional[Dict[str, str]]]:
    """
    Extracts one short positive quote and one short negative quote for a product:
      - Sourced from scored clauses with aspect tags.
      - Guaranteed de-duplicated (never duplicate quotes or quotes repeated across aspects).
    """
    pos_quote = None
    neg_quote = None
    used_texts = set()

    # 1. Search aspects sorted by mention volume
    sorted_aspects = sorted(aspects_list, key=lambda a: a.get("mentions", 0), reverse=True)

    # Positive quote search
    for asp in sorted_aspects:
        cat = asp.get("category", "General")
        quotes = asp.get("positive_quotes", [])
        for q in quotes:
            cleaned = q.strip().strip('"').strip("'")
            if cleaned and cleaned not in used_texts and len(cleaned) >= 15:
                pos_quote = {"text": cleaned, "aspect": cat}
                used_texts.add(cleaned)
                break
        if pos_quote:
            break

    # Negative quote search
    for asp in sorted_aspects:
        cat = asp.get("category", "General")
        quotes = asp.get("negative_quotes", [])
        for q in quotes:
            cleaned = q.strip().strip('"').strip("'")
            if cleaned and cleaned not in used_texts and len(cleaned) >= 15:
                neg_quote = {"text": cleaned, "aspect": cat}
                used_texts.add(cleaned)
                break
        if neg_quote:
            break

    # 2. Fallback to review clauses if aspect quotes were sparse
    if reviews_df is not None and (pos_quote is None or neg_quote is None):
        try:
            if hasattr(reviews_df, "iterrows"):
                for _, r in reviews_df.iterrows():
                    text = str(r.get("review_text", r.get("text", ""))).strip()
                    rating = float(r.get("review_rating", r.get("rating", 3.0)))
                    clauses = [c.strip() for c in re.split(r'[.,;!]', text) if len(c.strip()) >= 20]
                    for clause in clauses:
                        cleaned = clause.strip().strip('"').strip("'")
                        if cleaned in used_texts:
                            continue
                        if pos_quote is None and rating >= 4.0:
                            pos_quote = {"text": cleaned, "aspect": "Overall Experience"}
                            used_texts.add(cleaned)
                        elif neg_quote is None and rating <= 2.0:
                            neg_quote = {"text": cleaned, "aspect": "Overall Experience"}
                            used_texts.add(cleaned)
                        if pos_quote and neg_quote:
                            break
        except Exception:
            pass

    return {
        "positive": pos_quote,
        "negative": neg_quote
    }


def compare_products(product_items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Performs rich multi-product comparison across 2 or 3 items.
    Enforces:
      - Same-category constraint.
      - Aspect win requires >= 3 mentions per product; otherwise marked 'Not enough reviews'.
      - Verdict determination: 'Best pick' or 'Too close to call'.
      - Transparent 'The catch' line.
      - Plain-language scores and quote extraction.
    """
    if not product_items or len(product_items) < 2:
        return {
            "is_valid": False,
            "error": "Comparison requires at least 2 products.",
            "products": []
        }

    if len(product_items) > 3:
        product_items = product_items[:3]

    # 1. Enforce same-category only
    categories = []
    for item in product_items:
        prod = item.get("product", {})
        cat = prod.get("category", "General")
        categories.append(cat)

    unique_categories = list(dict.fromkeys(categories))
    if len(unique_categories) > 1:
        return {
            "is_valid": False,
            "error": f"Comparison requires products from the same category. Selected items span multiple categories: {', '.join(unique_categories)}. Please select products from the same category.",
            "categories": unique_categories,
            "products": [item.get("product", {}).get("product_name", "Unknown") for item in product_items]
        }

    category_name = unique_categories[0]
    num_products = len(product_items)

    # 2. Extract product headers and plain-language sentiment metrics
    product_summaries = []
    review_counts = []
    composite_scores = []

    for idx, item in enumerate(product_items):
        prod = item.get("product", {})
        summary = item.get("summary", {})
        reviews_df = item.get("reviews")

        name = prod.get("product_name", f"Product {idx + 1}")
        price = float(prod.get("price", 0.0))
        rating = float(prod.get("rating", 4.0))

        nss = float(summary.get("nss", 0.0))
        csat = float(summary.get("csat_estimate", 0.0))
        total_rev = int(summary.get("total_reviews", len(reviews_df) if reviews_df is not None else 0))
        pos_raw = summary.get("positive_pct")
        pos_pct = float(pos_raw) if pos_raw is not None else max(0.0, min(100.0, (nss + 100.0) / 2.0))

        neg_raw = summary.get("negative_pct")
        if neg_raw is not None:
            neg_pct = float(neg_raw)
        else:
            neu_raw = summary.get("neutral_pct")
            neu_pct = float(neu_raw) if neu_raw is not None else 0.0
            neg_pct = max(0.0, min(100.0, 100.0 - pos_pct - neu_pct))

        review_counts.append(total_rev)

        # Composite score calculation (30% rating, 45% normalized NSS, 25% CSAT)
        composite = (0.30 * (rating / 5.0 * 100.0)) + (0.45 * ((nss + 100.0) / 2.0)) + (0.25 * csat)
        composite_scores.append(round(composite, 1))

        # Plain language score label (5 levels)
        sentiment_label = get_plain_sentiment_label(nss, pos_pct=pos_pct, neg_pct=neg_pct)
        score_plain = f"{pos_pct:.0f}% positive, {neg_pct:.0f}% negative ({total_rev} reviews)"

        # Quotes
        quotes = extract_best_quotes_for_product(summary.get("aspects", []), reviews_df=reviews_df)

        product_summaries.append({
            "product_id": prod.get("product_id", ""),
            "product_name": name,
            "brand": prod.get("brand", ""),
            "category": category_name,
            "price": price,
            "rating": rating,
            "total_reviews": total_rev,
            "nss": nss,
            "csat": csat,
            "composite_score": composite,
            "sentiment_label": sentiment_label,
            "score_plain": score_plain,
            "pos_pct": pos_pct,
            "neg_pct": neg_pct,
            "quotes": quotes,
            "parsed_specs": prod.get("parsed_specs", {}),
            "image_url": prod.get("image_url", "")
        })

    # 3. Aspect sentiment comparison with >= 3 mentions rule
    # Gather all aspect keys
    all_aspect_keys = []
    aspect_map_by_prod = []
    for item in product_items:
        asp_dict = {a["category"]: a for a in item.get("summary", {}).get("aspects", [])}
        aspect_map_by_prod.append(asp_dict)
        for k in asp_dict.keys():
            if k not in all_aspect_keys:
                all_aspect_keys.append(k)

    aspect_comparisons = []
    aspect_wins = {p["product_id"]: 0 for p in product_summaries}
    undecided_aspects = 0

    for cat in all_aspect_keys:
        per_prod_data = []
        all_have_sufficient_data = True

        for idx, asp_map in enumerate(aspect_map_by_prod):
            asp_item = asp_map.get(cat, {})
            mentions = asp_item.get("mentions", 0)
            nss_val = asp_item.get("net_sentiment_score")
            pos_pct = asp_item.get("pos_pct", 0.0)

            # Rule: Aspect needs >= 3 mentions per product to count as a win
            if mentions < 3:
                all_have_sufficient_data = False

            per_prod_data.append({
                "product_id": product_summaries[idx]["product_id"],
                "product_name": product_summaries[idx]["product_name"],
                "mentions": mentions,
                "nss": nss_val if mentions > 0 else None,
                "pos_pct": pos_pct if mentions > 0 else 0.0,
                "has_min_mentions": mentions >= 3
            })

        if not all_have_sufficient_data:
            winner_text = "Not enough reviews"
            winner_pid = None
            undecided_aspects += 1
            status_note = "Requires ≥ 3 mentions per product to rank"
        else:
            # Rank products by NSS on this aspect
            valid_scores = [p["nss"] for p in per_prod_data if p["nss"] is not None]
            if len(valid_scores) == num_products:
                sorted_by_nss = sorted(per_prod_data, key=lambda x: x["nss"], reverse=True)
                top_delta = sorted_by_nss[0]["nss"] - sorted_by_nss[1]["nss"]
                if top_delta < 2.0:
                    winner_text = "Tie"
                    winner_pid = None
                    undecided_aspects += 1
                    status_note = "Within 2.0 sentiment balance"
                else:
                    winner_text = sorted_by_nss[0]["product_name"]
                    winner_pid = sorted_by_nss[0]["product_id"]
                    aspect_wins[winner_pid] += 1
                    status_note = f"Leads by +{top_delta:.1f} sentiment"
            else:
                winner_text = "Not enough reviews"
                winner_pid = None
                undecided_aspects += 1
                status_note = "Incomplete aspect data"

        aspect_comparisons.append({
            "category": cat,
            "per_product": per_prod_data,
            "winner": winner_text,
            "winner_pid": winner_pid,
            "is_counted": all_have_sufficient_data and winner_pid is not None,
            "status_note": status_note
        })

    # Sort aspects by total mentions across all products
    aspect_comparisons.sort(
        key=lambda a: sum(p["mentions"] for p in a["per_product"]),
        reverse=True
    )

    # Aspect summary line
    summary_parts = [
        f"{p['product_name']} wins {aspect_wins[p['product_id']]} aspect{'s' if aspect_wins[p['product_id']] != 1 else ''}"
        for p in product_summaries
    ]
    aspect_summary_line = f"{', '.join(summary_parts)}, {undecided_aspects} undecided"

    # 4. Verdict Determination
    min_reviews = min(review_counts) if review_counts else 0
    max_reviews = max(review_counts) if review_counts else 0
    total_sample = sum(review_counts)

    # Confidence label based on sample size
    if min_reviews < 10 or total_sample < 30:
        confidence_label = f"Low confidence ({min_reviews} reviews)"
        confidence_tier = "Low"
    elif min_reviews < 30 or total_sample < 75:
        confidence_label = f"Medium confidence ({min_reviews} reviews)"
        confidence_tier = "Medium"
    else:
        confidence_label = f"High confidence ({min_reviews} reviews)"
        confidence_tier = "High"

    # Sort products by composite score descending
    sorted_prods = sorted(product_summaries, key=lambda p: p["composite_score"], reverse=True)
    top_p = sorted_prods[0]
    runner_up = sorted_prods[1]
    score_diff = top_p["composite_score"] - runner_up["composite_score"]

    is_too_close = False
    verdict_title = ""
    verdict_reason = ""
    the_catch = ""

    # Condition A: Tiny sample size (< 10 reviews on any product)
    if min_reviews < 10:
        is_too_close = True
        verdict_title = "Too close to call"
        verdict_reason = (
            f"Review counts are too small ({min_reviews} reviews on {sorted_prods[-1]['product_name']}) "
            "to reliably pick a definitive winner without statistical noise."
        )
        the_catch = "Compare individual aspect sentiment and differing specs below to choose based on your exact usage priorities."

    # Condition B: Severe sample size imbalance (ratio >= 4:1 with small base)
    elif min_reviews < 30 and (max_reviews / max(1, min_reviews)) >= 4.0:
        is_too_close = True
        verdict_title = "Too close to call"
        verdict_reason = (
            f"Review counts are heavily imbalanced ({min_reviews} vs {max_reviews} reviews). "
            "A larger review sample is required on the smaller product before confirming a definitive winner."
        )
        the_catch = f"Examine whether {runner_up['product_name']}'s price point offers a compelling reason to purchase despite fewer reviews."

    # Condition C: Scores within 5 points
    elif score_diff <= 5.0:
        price_top = top_p["price"]
        price_runner = runner_up["price"]

        # Value tie-breaker: Can break tie only when explicitly stated and price delta is significant (>= 15%)
        if price_runner > 0 and price_top <= price_runner * 0.85:
            price_save = price_runner - price_top
            verdict_title = f"Best pick: {top_p['product_name']}"
            verdict_reason = (
                f"Customer satisfaction is tied within {score_diff:.1f} points; {top_p['product_name']} is recommended "
                f"due to its significantly lower price of ₹{price_top:,.0f} (saves ₹{price_save:,.0f})."
            )
            # The catch: what the other does better
            runner_wins = [a["category"] for a in aspect_comparisons if a.get("winner_pid") == runner_up["product_id"]]
            if runner_wins:
                the_catch = f"The catch: {runner_up['product_name']} is rated higher by buyers for {', '.join(runner_wins[:2])}."
            else:
                the_catch = f"The catch: {runner_up['product_name']} offers comparable performance if found on discount."
        elif price_top > 0 and price_runner <= price_top * 0.85:
            price_save = price_top - price_runner
            verdict_title = f"Best pick: {runner_up['product_name']}"
            verdict_reason = (
                f"Customer satisfaction is tied within {score_diff:.1f} points; {runner_up['product_name']} is recommended "
                f"due to its significantly lower price of ₹{price_runner:,.0f} (saves ₹{price_save:,.0f})."
            )
            top_wins = [a["category"] for a in aspect_comparisons if a.get("winner_pid") == top_p["product_id"]]
            if top_wins:
                the_catch = f"The catch: {top_p['product_name']} scored slightly higher in {', '.join(top_wins[:2])}."
            else:
                the_catch = f"The catch: {top_p['product_name']} remains a strong alternative if brand preference aligns."
        else:
            is_too_close = True
            verdict_title = "Too close to call"
            verdict_reason = (
                f"Composite decision scores are within {score_diff:.1f} points ({top_p['composite_score']:.1f} vs {runner_up['composite_score']:.1f}), "
                "indicating consumer satisfaction is virtually neck-and-neck."
            )
            the_catch = "Compare individual aspect bar pairs and differing specifications below to decide based on your personal priorities."

    # Condition D: Clear, defensible winner
    else:
        verdict_title = f"Best pick: {top_p['product_name']}"
        lead_aspects = [a["category"] for a in aspect_comparisons if a.get("winner_pid") == top_p["product_id"]]
        if lead_aspects:
            aspect_phrase = f" across {', '.join(lead_aspects[:3])}"
        else:
            aspect_phrase = ""
        verdict_reason = (
            f"{top_p['product_name']} leads overall customer satisfaction with higher composite performance "
            f"(+{score_diff:.1f} score delta){aspect_phrase}."
        )

        # The catch line: what the runner up product does better or its cheaper price
        runner_wins = [a["category"] for a in aspect_comparisons if a.get("winner_pid") == runner_up["product_id"]]
        if runner_up["price"] < top_p["price"]:
            price_save = top_p["price"] - runner_up["price"]
            if runner_wins:
                the_catch = (
                    f"The catch: {runner_up['product_name']} costs ₹{price_save:,.0f} less and "
                    f"leads customer sentiment in {', '.join(runner_wins[:2])}."
                )
            else:
                the_catch = f"The catch: {runner_up['product_name']} is priced ₹{price_save:,.0f} lower for budget-conscious shoppers."
        elif runner_wins:
            the_catch = f"The catch: {runner_up['product_name']} is rated higher by reviewers specifically for {', '.join(runner_wins[:2])}."
        else:
            the_catch = f"The catch: {runner_up['product_name']} provides a close alternative with comparable core hardware."

    # 5. Specifications comparison with objective highlighting
    all_spec_keys = []
    for p in product_summaries:
        for k in p["parsed_specs"].keys():
            if k not in all_spec_keys:
                all_spec_keys.append(k)

    spec_comparison_rows = []
    for dim in all_spec_keys:
        values = [p["parsed_specs"].get(dim, "N/A") for p in product_summaries]
        normalized_vals = [str(v).strip().lower() for v in values]
        is_different = len(set(normalized_vals)) > 1

        # Check for objective winner
        numeric_vals = [parse_objective_spec_value(dim, v) for v in values]
        better_idx = None
        if is_different and all(n is not None for n in numeric_vals):
            higher_better = is_objective_higher_better(dim)
            if higher_better:
                max_val = max(numeric_vals)
                if numeric_vals.count(max_val) == 1:
                    better_idx = numeric_vals.index(max_val)
            else:
                min_val = min(numeric_vals)
                if numeric_vals.count(min_val) == 1:
                    better_idx = numeric_vals.index(min_val)

        row_data = {
            "dimension": dim,
            "values": values,
            "is_different": is_different,
            "better_idx": better_idx
        }
        spec_comparison_rows.append(row_data)

    return {
        "is_valid": True,
        "category": category_name,
        "num_products": num_products,
        "products": product_summaries,
        "verdict": {
            "title": verdict_title,
            "reason": verdict_reason,
            "confidence_label": confidence_label,
            "confidence_tier": confidence_tier,
            "the_catch": the_catch,
            "is_too_close": is_too_close
        },
        "aspect_section": {
            "aspects": aspect_comparisons,
            "wins": aspect_wins,
            "undecided": undecided_aspects,
            "summary_line": aspect_summary_line
        },
        "specs_table": {
            "all_rows": spec_comparison_rows,
            "diff_rows": [r for r in spec_comparison_rows if r["is_different"]]
        }
    }


def compare_two_products(
    prod_a: Dict[str, Any],
    reviews_a_summary: Dict[str, Any],
    prod_b: Dict[str, Any],
    reviews_b_summary: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Backwards-compatible side-by-side comparison between Product A and Product B.
    Delegates to compare_products while maintaining legacy output dictionary keys.
    """
    item_a = {"product": prod_a, "summary": reviews_a_summary}
    item_b = {"product": prod_b, "summary": reviews_b_summary}

    res = compare_products([item_a, item_b])

    if not res.get("is_valid", True):
        return {
            "product_a": prod_a.get("product_name", "Product A"),
            "product_b": prod_b.get("product_name", "Product B"),
            "overall_winner": "Invalid Comparison",
            "verdict_reason": res.get("error", "Cannot compare products."),
            "kpi_summary": {"wins_a": 0, "wins_b": 0, "ties": 0},
            "spec_comparison": [],
            "aspect_deltas": []
        }

    # Map back to legacy structure for callers
    name_a = prod_a.get("product_name", "Product A")
    name_b = prod_b.get("product_name", "Product B")
    pid_a = prod_a.get("product_id", "")
    pid_b = prod_b.get("product_id", "")

    wins_a = res["aspect_section"]["wins"].get(pid_a, 0)
    wins_b = res["aspect_section"]["wins"].get(pid_b, 0)
    ties = res["aspect_section"]["undecided"]

    legacy_aspects = []
    for asp in res["aspect_section"]["aspects"]:
        d_a = asp["per_product"][0]
        d_b = asp["per_product"][1]
        nss_a = d_a["nss"]
        nss_b = d_b["nss"]
        has_a = d_a["mentions"] > 0
        has_b = d_b["mentions"] > 0
        delta = round(nss_a - nss_b, 1) if nss_a is not None and nss_b is not None else None

        legacy_aspects.append({
            "category": asp["category"],
            "has_evidence_a": has_a,
            "has_evidence_b": has_b,
            "nss_a": nss_a,
            "nss_b": nss_b,
            "score_a_display": f"{nss_a:+.1f} ({d_a['mentions']} mentions)" if nss_a is not None else "Insufficient review data",
            "score_b_display": f"{nss_b:+.1f} ({d_b['mentions']} mentions)" if nss_b is not None else "Insufficient review data",
            "mentions_a": d_a["mentions"],
            "mentions_b": d_b["mentions"],
            "delta": delta,
            "delta_display": f"{abs(delta):.1f} pts" if delta is not None else "N/A",
            "winner": asp["winner"]
        })

    legacy_specs = []
    for s in res["specs_table"]["all_rows"]:
        legacy_specs.append({
            "dimension": s["dimension"],
            "product_a": s["values"][0],
            "product_b": s["values"][1],
            "is_different": s["is_different"]
        })

    return {
        "product_a": name_a,
        "product_b": name_b,
        "overall_winner": res["verdict"]["title"].replace("Best pick: ", ""),
        "verdict_reason": res["verdict"]["reason"],
        "kpi_summary": {
            "nss_a": reviews_a_summary.get("nss", 0.0),
            "nss_b": reviews_b_summary.get("nss", 0.0),
            "csat_a": reviews_a_summary.get("csat_estimate", 0.0),
            "csat_b": reviews_b_summary.get("csat_estimate", 0.0),
            "wins_a": wins_a,
            "wins_b": wins_b,
            "ties": ties
        },
        "spec_comparison": legacy_specs,
        "aspect_deltas": legacy_aspects
    }
