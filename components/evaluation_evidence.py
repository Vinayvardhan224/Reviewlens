"""
Unified Ground-Truth Evaluation & Evidence Overview Component (Task 3).
Reads ALL datasets, accuracy/precision/recall/F1, confusion matrices, per-class metrics,
and 10 annotated error-analysis examples dynamically from results/*.json and results/error_analysis.csv.
Zero hardcoded benchmark numbers.
"""

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
import streamlit as st

from components.charts import create_confusion_matrix_heatmap
from components.theme import apply_glass_layout

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"

_CAUSE_REASON_MAP = {
    "negation": "Negation or double-negative phrase flipped apparent lexical polarity.",
    "boundary_neutral": "Mixed 3-star review fell outside strict neutral deadband or leaned positive/negative.",
    "lexical_ambiguity": "Mixed positive and negative terms caused net score ambiguity.",
    "spelling_typo": "Typo or misspelling weakened token lexicon lookup.",
    "sarcasm": "Ironic praise masked genuine defect complaint.",
    "tokenization_boundary": "Missing space around punctuation merged adjacent tokens.",
}


def load_evaluation_artifacts(results_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Load results/model_comparison.json, results/fake_review_metrics.json, and error_analysis.csv."""
    rdir = Path(results_dir) if results_dir else RESULTS_DIR
    comp = json.loads((rdir / "model_comparison.json").read_text(encoding="utf-8"))
    spam = json.loads((rdir / "fake_review_metrics.json").read_text(encoding="utf-8"))
    err_df = pd.read_csv(rdir / "error_analysis.csv")
    return {"comparison": comp, "spam": spam, "error_df": err_df}


def compute_per_class_metrics(
    cm: List[List[int]],
    labels: List[str],
    class_f1: Dict[str, float],
) -> List[Dict[str, Any]]:
    """Derive exact per-class support, precision, recall, and attach JSON F1 cleanly."""
    mat = np.asarray(cm, dtype=float)
    rows: List[Dict[str, Any]] = []
    for idx, label in enumerate(labels):
        tp = float(mat[idx, idx])
        col_sum = float(mat[:, idx].sum())
        row_sum = float(mat[idx, :].sum())
        prec = round(tp / col_sum, 4) if col_sum > 0 else 0.0
        rec = round(tp / row_sum, 4) if row_sum > 0 else 0.0
        f1_val = float(class_f1.get(label.lower(), 0.0))
        rows.append({
            "Class": label,
            "Support": int(row_sum),
            "Precision": f"{prec:.4f}",
            "Recall": f"{rec:.4f}",
            "F1-Score": f"{f1_val:.4f}",
        })
    return rows


def format_error_analysis_examples(err_df: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    """Return top `limit` error-analysis cases with a one-line human-readable reason each."""
    sub = err_df.head(limit).copy()
    records = []
    for _, row in sub.iterrows():
        cause = str(row.get("suspected_cause", "")).strip()
        reason = _CAUSE_REASON_MAP.get(cause, f"Misclassified due to {cause or 'domain phrasing variation'}.")
        snippet = " ".join(str(row.get("text", "")).split())
        if len(snippet) > 95:
            snippet = snippet[:92].rstrip() + "..."
        records.append({
            "Model": str(row.get("model", "")),
            "True -> Pred": f"{row.get('true_label', '')} -> {row.get('predicted_label', '')}",
            "Review Excerpt": snippet,
            "One-Line Reason": reason,
        })
    return pd.DataFrame(records)


def render_unified_evaluation_section(
    system_limitations: List[Dict[str, str]],
    results_dir: Optional[Path] = None,
) -> None:
    """
    Render one consolidated, JSON-backed Evaluation Summary section on Model Evaluation:
      - Datasets (name, size)
      - Accuracy / Precision / Recall / F1 from results/*.json
      - Confusion Matrix chart
      - Per-class metrics
      - 10 error-analysis examples from results/error_analysis.csv with 1-line reasons
      - Limitations tile
    """
    try:
        art = load_evaluation_artifacts(results_dir=results_dir)
    except Exception as exc:
        st.warning(f"Could not load evaluation results artifacts: {exc}")
        return

    comp = art["comparison"]
    spam = art["spam"]
    err_df = art["error_df"]

    vader = comp["vader"]
    logreg = comp["logistic_regression"]

    st.markdown("### 📊 Unified Evaluation Evidence (Live from `results/*.json`)")

    # 1. Datasets table (name, size)
    ds_rows = [
        {
            "Dataset": comp["dataset_name"],
            "Total Samples": comp["total_samples"],
            "Train / Val / Test": f"{comp['splits']['train']} / {comp['splits']['val']} / {comp['splits']['test']}",
            "Task": "3-Class Sentiment (Negative / Neutral / Positive)",
        },
        {
            "Dataset": spam["dataset_name"],
            "Total Samples": spam["sample_sizes"]["total"],
            "Train / Val / Test": f"{spam['sample_sizes']['train']} / {spam['sample_sizes']['val']} / {spam['sample_sizes']['test']}",
            "Task": "Binary Deceptive vs Genuine Review Detection",
        },
    ]
    st.markdown("#### Evaluated Datasets")
    st.dataframe(pd.DataFrame(ds_rows), use_container_width=True, hide_index=True)

    # 2. Headline metrics strictly from results/*.json
    st.markdown("#### Summary Metrics (`results/model_comparison.json` & `results/fake_review_metrics.json`)")
    summary_rows = [
        {
            "Model": "VADER (Rule-Based)",
            "Accuracy": f"{vader['accuracy'] * 100:.2f}%",
            "Precision": f"{vader['macro_precision'] * 100:.2f}%",
            "Recall": f"{vader['macro_recall'] * 100:.2f}%",
            "F1-Score": f"{vader['macro_f1']:.4f}",
        },
        {
            "Model": f"TF-IDF + Logistic Regression (C={comp['hyperparameters']['best_c']})",
            "Accuracy": f"{logreg['accuracy'] * 100:.2f}%",
            "Precision": f"{logreg['macro_precision'] * 100:.2f}%",
            "Recall": f"{logreg['macro_recall'] * 100:.2f}%",
            "F1-Score": f"{logreg['macro_f1']:.4f}",
        },
        {
            "Model": spam["model_type"],
            "Accuracy": f"{spam['accuracy'] * 100:.2f}%",
            "Precision": f"{spam['precision'] * 100:.2f}%",
            "Recall": f"{spam['recall'] * 100:.2f}%",
            "F1-Score": f"{spam['f1_score']:.4f}",
        },
    ]
    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

    # 3. Confusion Matrix Chart & Per-Class Metrics
    c_cm, c_cls = st.columns([1.0, 1.2])
    labels_3 = ["Negative", "Neutral", "Positive"]
    with c_cm:
        st.markdown("#### Confusion Matrix (TF-IDF + LogReg Held-Out Test)")
        fig_cm = create_confusion_matrix_heatmap(logreg["confusion_matrix"], labels=labels_3)
        st.plotly_chart(apply_glass_layout(fig_cm), use_container_width=True, key="unified_eval_cm_chart")
    with c_cls:
        st.markdown("#### Per-Class Metrics (TF-IDF + LogReg)")
        cls_df = pd.DataFrame(compute_per_class_metrics(logreg["confusion_matrix"], labels_3, logreg["class_f1"]))
        st.dataframe(cls_df, use_container_width=True, hide_index=True)

        st.markdown("#### Per-Class F1 (VADER Lexicon)")
        v_cls_df = pd.DataFrame(compute_per_class_metrics(vader["confusion_matrix"], labels_3, vader["class_f1"]))
        st.dataframe(v_cls_df, use_container_width=True, hide_index=True)

    # 4. Top 10 Error-Analysis Examples with 1-line reason each
    st.markdown("#### Top 10 Error-Analysis Examples (`results/error_analysis.csv`)")
    err_table = format_error_analysis_examples(err_df, limit=10)
    st.dataframe(err_table, use_container_width=True, hide_index=True)

    # 5. Limitations Tile
    lim_items = "".join(
        f"<li><b>{html.escape(item['title'])}:</b> {html.escape(item['description'])}</li>"
        for item in system_limitations
    )
    st.markdown(
        '<div class="rl-glass-strong">'
        '<div class="rl-tile-title" style="color: var(--mixed);">⚠️ Limitations & Known Constraints</div>'
        '<div style="font-size: 0.9rem; line-height: 1.6; color: var(--text);">'
        f'<ul style="margin: 0.4rem 0 0 1.2rem; padding: 0;">{lim_items}</ul>'
        '</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown("---")
