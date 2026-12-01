"""
Generate README.md benchmark results and dynamic unit-test count directly from
results/*.json, modules.evaluation, and unittest discovery.
Usage:
    python scripts/update_readme_results.py
"""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
README_PATH = ROOT / "README.md"
MODEL_COMP_PATH = ROOT / "results" / "model_comparison.json"
FAKE_METRICS_PATH = ROOT / "results" / "fake_review_metrics.json"


def count_unit_tests() -> tuple[int, int]:
    """Count discovered test cases and test modules dynamically."""
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    test_files = list((ROOT / "tests").glob("test_*.py"))
    return suite.countTestCases(), len(test_files)


def build_results_markdown() -> str:
    """Build deterministic Markdown results tables from results/*.json and evaluation benchmarks."""
    lines = []

    if MODEL_COMP_PATH.exists():
        mc = json.loads(MODEL_COMP_PATH.read_text(encoding="utf-8"))
        vader = mc["vader"]
        lr = mc["logistic_regression"]
        delta = mc["delta"]
        splits = mc["splits"]

        lines.extend([
            f"#### 1. Real E-Commerce Sentiment Benchmark (`results/model_comparison.json` — {mc['dataset_name']}, $N={mc['total_samples']}$: {splits['train']} train / {splits['val']} val / {splits['test']} test)",
            "",
            "| Metric | VADER Lexicon | TF-IDF + Logistic Regression | Delta |",
            "| :--- | :---: | :---: | :---: |",
            f"| **Test Accuracy** | **{vader['accuracy'] * 100:.2f}%** | **{lr['accuracy'] * 100:.2f}%** | `{delta['accuracy_gain_pct']:+.2f}%` |",
            f"| **Macro F1** | **{vader['macro_f1']:.4f}** | **{lr['macro_f1']:.4f}** | `{delta['f1_gain']:+.4f}` |",
            f"| **Macro Precision** | {vader['macro_precision'] * 100:.2f}% | {lr['macro_precision'] * 100:.2f}% | `{(lr['macro_precision'] - vader['macro_precision']) * 100:+.2f}%` |",
            f"| **Macro Recall** | {vader['macro_recall'] * 100:.2f}% | {lr['macro_recall'] * 100:.2f}% | `{(lr['macro_recall'] - vader['macro_recall']) * 100:+.2f}%` |",
            f"| **Negative F1** | {vader['class_f1']['negative']:.4f} | {lr['class_f1']['negative']:.4f} | `{lr['class_f1']['negative'] - vader['class_f1']['negative']:+.4f}` |",
            f"| **Neutral F1** | {vader['class_f1']['neutral']:.4f} | {lr['class_f1']['neutral']:.4f} | `{lr['class_f1']['neutral'] - vader['class_f1']['neutral']:+.4f}` |",
            f"| **Positive F1** | {vader['class_f1']['positive']:.4f} | {lr['class_f1']['positive']:.4f} | `{lr['class_f1']['positive'] - vader['class_f1']['positive']:+.4f}` |",
            "",
        ])

    if FAKE_METRICS_PATH.exists():
        fm = json.loads(FAKE_METRICS_PATH.read_text(encoding="utf-8"))
        sz = fm["sample_sizes"]
        lines.extend([
            f"#### 2. Deceptive Opinion Spam Classifier (`results/fake_review_metrics.json` — {fm['dataset_name']}, $N={sz['total']}$: {sz['train']} train / {sz['val']} val / {sz['test']} test)",
            "",
            "| Model Architecture | Test Accuracy | Precision | Recall | F1-Score |",
            "| :--- | :---: | :---: | :---: | :---: |",
            f"| {fm['model_type']} | **{fm['accuracy'] * 100:.2f}%** | **{fm['precision'] * 100:.2f}%** | **{fm['recall'] * 100:.2f}%** | **{fm['f1_score'] * 100:.2f}%** |",
            "",
            f"> *{fm['domain_caveat']}*",
            "",
        ])

    # Include code-computed public benchmarks (SST-2 & SemEval) for completeness
    from modules.evaluation import evaluate_sst2_public_benchmark, evaluate_semeval_aspect_benchmark

    sst2 = evaluate_sst2_public_benchmark()
    semeval = evaluate_semeval_aspect_benchmark()

    if sst2.get("status") == "ok":
        lines.extend([
            f"#### 3. Public Polarity Cross-Validation ({sst2['benchmark_name']}, $N={sst2['sample_size']}$)",
            "",
            "| Model | Accuracy | Macro F1 | Provenance |",
            "| :--- | :---: | :---: | :--- |",
            f"| VADER Lexicon (3-class exact / binary polarized) | {sst2['vader_accuracy_all'] * 100:.2f}% / {sst2['vader_accuracy_binary'] * 100:.2f}% | {sst2['vader_f1_macro']:.3f} | Locally computed |",
            f"| {sst2['baseline_model']} | {sst2['baseline_accuracy'] * 100:.2f}% | {sst2['baseline_f1_macro']:.3f} | Locally computed |",
            f"| {sst2['transformer_model']} | {sst2['transformer_accuracy'] * 100:.1f}% | {sst2['transformer_f1_macro']:.3f} | Published reference value (HuggingFace/GLUE) |",
            "",
        ])

    if semeval.get("status") == "ok":
        lines.extend([
            f"#### 4. Gold Aspect Extraction ({semeval['benchmark_name']}, $N={semeval['total_sentences_evaluated']}$ sentences)",
            "",
            "| Method | Precision | Recall | F1-Score |",
            "| :--- | :---: | :---: | :---: |",
            f"| {semeval['extraction_method']} | **{semeval['precision'] * 100:.1f}%** | **{semeval['recall'] * 100:.1f}%** | **{semeval['f1_score'] * 100:.1f}%** |",
            "",
        ])

    return "\n".join(lines).strip()


def update_readme() -> dict:
    """Update README.md marker sections with real generated results and test count."""
    readme_text = README_PATH.read_text(encoding="utf-8")
    test_count, module_count = count_unit_tests()
    results_md = build_results_markdown()

    test_summary = f"**{test_count} automated unit tests** across **{module_count} test modules**"

    updated = re.sub(
        r"<!-- RESULTS_START -->.*?<!-- RESULTS_END -->",
        f"<!-- RESULTS_START -->\n{results_md}\n<!-- RESULTS_END -->",
        readme_text,
        flags=re.DOTALL,
    )
    updated = re.sub(
        r"<!-- TEST_COUNT_START -->.*?<!-- TEST_COUNT_END -->",
        f"<!-- TEST_COUNT_START -->{test_summary}<!-- TEST_COUNT_END -->",
        updated,
        flags=re.DOTALL,
    )
    updated = re.sub(
        r"<!-- TEST_COUNT_SHORT_START -->.*?<!-- TEST_COUNT_SHORT_END -->",
        f"<!-- TEST_COUNT_SHORT_START -->{test_count} tests<!-- TEST_COUNT_SHORT_END -->",
        updated,
        flags=re.DOTALL,
    )

    README_PATH.write_text(updated, encoding="utf-8")
    return {"test_count": test_count, "module_count": module_count}


if __name__ == "__main__":
    stats = update_readme()
    print(f"Updated README.md with {stats['test_count']} tests across {stats['module_count']} modules.")
