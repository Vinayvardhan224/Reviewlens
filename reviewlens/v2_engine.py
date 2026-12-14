"""ReviewLens v2 Deep NLP & Multi-Corpus Query Engine.

Combines three complementary NLP paradigms:
1. Quantized RoBERTa Transformer (ONNX Runtime CPU inference)
2. Large-scale 3-class TF-IDF + Logistic Regression (trained on 86.9k real reviews)
3. Domain VADER + 3-token negation scope + Contrastive Clause ABSA

Plus:
- Real spaCy syntactic dependency tree & grammatical (target, relation, opinion) triplets
- Leave-One-Out token attribution & live word-perturbation ("What-If") scoring
- 9-metric stylometric + TF-IDF deceptive review detector (trained on 40.5k reviews)
- Sub-50ms SQLite FTS5 search, catalog queries, and 2D MiniLM cluster explorer
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import joblib
import numpy as np
import onnxruntime as ort
import spacy
from nltk.sentiment import SentimentIntensityAnalyzer
from scipy.sparse import csr_matrix, hstack
from tokenizers import Tokenizer

from modules.aspect_analysis import extract_aspects_from_sentence
from modules.preprocessing import clean_text, split_into_aspect_clauses, split_into_sentences
from modules.secrets_util import get_secret

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "reviewlens_v2.db"
MODELS_DIR = BASE_DIR / "models"
ROBERTA_DIR = MODELS_DIR / "onnx" / "roberta_sentiment"
MINILM_DIR = MODELS_DIR / "onnx" / "minilm_embed"
SENT_JOBLIB = MODELS_DIR / "v2_sentiment_3class.joblib"
FAKE_JOBLIB = MODELS_DIR / "v2_fake_detector.joblib"
BENCHMARKS_JSON = BASE_DIR / "results" / "v2_benchmarks.json"

FIRST_PERSON_WORDS: Set[str] = {"i", "me", "my", "mine", "myself", "we", "our", "us", "ours"}
OPINION_DEPS: Set[str] = {"amod", "acomp", "advmod", "attr", "xcomp", "ccomp", "oprd"}
ASPECT_NOUN_POS: Set[str] = {"NOUN", "PROPN"}

_INIT_LOCK = threading.Lock()
_CACHE: Dict[str, Any] = {}


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits)
    exps = np.exp(shifted)
    return exps / np.sum(exps)


def _extract_stylometry_vector(text: str) -> Tuple[np.ndarray, List[Dict[str, Any]]]:
    words = re.findall(r"[A-Za-z']+", text)
    n_words = max(len(words), 1)
    lower_words = [w.lower() for w in words]
    n_chars = max(len(text), 1)
    ttr = len(set(lower_words)) / n_words
    avg_wlen = sum(len(w) for w in words) / n_words if words else 0.0
    upper_ratio = sum(1 for c in text if c.isupper()) / n_chars
    exclam = min(text.count("!") / 5.0, 1.0)
    fp_ratio = sum(1 for w in lower_words if w in FIRST_PERSON_WORDS) / n_words
    digit_ratio = sum(1 for c in text if c.isdigit()) / n_chars
    bigrams = list(zip(lower_words, lower_words[1:]))
    rep_ratio = 1.0 - (len(set(bigrams)) / max(len(bigrams), 1)) if bigrams else 0.0

    vec = np.array(
        [[
            min(n_words / 200.0, 1.5),
            min(n_chars / 1000.0, 1.5),
            min(avg_wlen / 10.0, 1.5),
            ttr,
            upper_ratio * 5.0,
            exclam,
            fp_ratio * 3.0,
            digit_ratio * 5.0,
            rep_ratio,
        ]],
        dtype=np.float32,
    )
    breakdown = [
        {"key": "type_token_ratio", "label": "Lexical Diversity (TTR)", "value": round(ttr, 3), "hint": "Unique words / total words"},
        {"key": "first_person_ratio", "label": "1st-Person Pronouns", "value": round(fp_ratio, 3), "hint": "I / my / we ratio"},
        {"key": "bigram_repetition", "label": "Bigram Repetition", "value": round(rep_ratio, 3), "hint": "Repeated 2-word templates"},
        {"key": "avg_word_length", "label": "Mean Word Length", "value": round(avg_wlen, 2), "hint": "Characters per word"},
        {"key": "exclamation_density", "label": "Exclamation Intensity", "value": int(text.count("!")), "hint": "Total ! marks"},
        {"key": "uppercase_ratio", "label": "Uppercase Density", "value": round(upper_ratio, 3), "hint": "SHOUTING / caps ratio"},
    ]
    return vec, breakdown


def _ensure_models() -> Dict[str, Any]:
    """Thread-safe lazy loader for spaCy, RoBERTa ONNX, Linear models, and VADER."""
    if _CACHE.get("ready"):
        return _CACHE

    with _INIT_LOCK:
        if _CACHE.get("ready"):
            return _CACHE

        try:
            nlp = spacy.load("en_core_web_sm")
        except Exception:
            nlp = spacy.blank("en")

        sia = SentimentIntensityAnalyzer()

        roberta_sess = None
        roberta_tok = None
        onnx_file = ROBERTA_DIR / "model_quantized.onnx"
        tok_file = ROBERTA_DIR / "tokenizer.json"
        if onnx_file.exists() and tok_file.exists():
            roberta_sess = ort.InferenceSession(str(onnx_file), providers=["CPUExecutionProvider"])
            roberta_tok = Tokenizer.from_file(str(tok_file))
            roberta_tok.enable_truncation(max_length=160)

        sent_bundle = joblib.load(SENT_JOBLIB) if SENT_JOBLIB.exists() else None
        fake_bundle = joblib.load(FAKE_JOBLIB) if FAKE_JOBLIB.exists() else None

        emb_sess = None
        emb_tok = None
        emb_onnx = MINILM_DIR / "model_quantized.onnx"
        emb_tok_f = MINILM_DIR / "tokenizer.json"
        if emb_onnx.exists() and emb_tok_f.exists():
            emb_sess = ort.InferenceSession(str(emb_onnx), providers=["CPUExecutionProvider"])
            emb_tok = Tokenizer.from_file(str(emb_tok_f))
            emb_tok.enable_truncation(max_length=96)
            emb_tok.enable_padding(pad_id=0, pad_token="[PAD]")

        _CACHE.update(
            {
                "ready": True,
                "nlp": nlp,
                "sia": sia,
                "roberta_sess": roberta_sess,
                "roberta_tok": roberta_tok,
                "emb_sess": emb_sess,
                "emb_tok": emb_tok,
                "sent_bundle": sent_bundle,
                "fake_bundle": fake_bundle,
            }
        )
        return _CACHE


def _predict_roberta(text: str, cache: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    sess = cache.get("roberta_sess")
    tok = cache.get("roberta_tok")
    if sess is None or tok is None or not text.strip():
        return None
    t0 = time.perf_counter()
    enc = tok.encode(text)
    ids = np.array([enc.ids], dtype=np.int64)
    mask = np.array([enc.attention_mask], dtype=np.int64)
    logits = sess.run(None, {"input_ids": ids, "attention_mask": mask})[0][0]
    probs = _softmax(np.asarray(logits, dtype=np.float64))
    classes = ["negative", "neutral", "positive"]
    pred_idx = int(np.argmax(probs))
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "model": "RoBERTa-ONNX (Transformer)",
        "label": classes[pred_idx].upper(),
        "confidence": round(float(probs[pred_idx]), 4),
        "probs": {c: round(float(probs[i]), 4) for i, c in enumerate(classes)},
        "latency_ms": elapsed_ms,
        "score_signed": round(float(probs[2] - probs[0]), 4),
    }


def _predict_linear(text: str, cache: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    bundle = cache.get("sent_bundle")
    if bundle is None or not text.strip():
        return None
    t0 = time.perf_counter()
    vec = bundle["vectorizer"]
    clf = bundle["classifier"]
    classes = bundle.get("classes", ["negative", "neutral", "positive"])
    probs = clf.predict_proba(vec.transform([text]))[0]
    pred_idx = int(np.argmax(probs))
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "model": "TF-IDF + LogReg (86.9k Amazon)",
        "label": str(classes[pred_idx]).upper(),
        "confidence": round(float(probs[pred_idx]), 4),
        "probs": {str(c): round(float(probs[i]), 4) for i, c in enumerate(classes)},
        "latency_ms": elapsed_ms,
        "score_signed": round(float(probs[2] - probs[0]), 4),
    }


def _predict_vader(text: str, cache: Dict[str, Any]) -> Dict[str, Any]:
    t0 = time.perf_counter()
    sia: SentimentIntensityAnalyzer = cache["sia"]
    scores = sia.polarity_scores(text)
    comp = float(scores["compound"])
    lbl = "POSITIVE" if comp >= 0.05 else ("NEGATIVE" if comp <= -0.05 else "NEUTRAL")
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "model": "VADER Lexicon (Rule Baseline)",
        "label": lbl,
        "confidence": round(abs(comp), 4),
        "compound": round(comp, 4),
        "probs": {
            "negative": round(float(scores["neg"]), 4),
            "neutral": round(float(scores["neu"]), 4),
            "positive": round(float(scores["pos"]), 4),
        },
        "latency_ms": elapsed_ms,
        "score_signed": round(comp, 4),
    }


def _extract_dependency_graph(text: str, cache: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Run spaCy dependency parser for interactive SVG syntax arcs + (target, opinion) triplets."""
    nlp = cache["nlp"]
    doc = nlp(text[:1200])
    sentences = list(doc.sents) if doc.has_annotation("SENT_START") else [doc]

    triplets: List[Dict[str, Any]] = []
    for sent in sentences:
        sent_tokens = [tok for tok in sent if not tok.is_space]
        for tok in sent_tokens:
            has_neg = any(child.dep_ == "neg" for child in tok.children)
            if tok.dep_ in {"amod", "compound"} and tok.head.pos_ in ASPECT_NOUN_POS and tok.pos_ in {"ADJ", "VERB"}:
                neg_head = any(c.dep_ == "neg" for c in tok.head.children) or has_neg
                triplets.append(
                    {
                        "target": tok.head.text,
                        "opinion": tok.text,
                        "relation": tok.dep_,
                        "negated": neg_head,
                        "phrase": f"{'not ' if neg_head else ''}{tok.text} -> {tok.head.text}",
                    }
                )
            elif tok.pos_ == "AUX" or tok.dep_ == "ROOT":
                subjs = [c for c in tok.children if c.dep_ in {"nsubj", "nsubjpass"} and c.pos_ in ASPECT_NOUN_POS]
                acomps = [c for c in tok.children if c.dep_ in {"acomp", "attr", "oprd"} and c.pos_ in {"ADJ", "NOUN"}]
                neg_root = any(c.dep_ == "neg" for c in tok.children)
                for s in subjs:
                    for a in acomps:
                        neg_a = neg_root or any(c.dep_ == "neg" for c in a.children)
                        triplets.append(
                            {
                                "target": s.text,
                                "opinion": a.text,
                                "relation": f"{s.dep_}->{a.dep_}",
                                "negated": neg_a,
                                "phrase": f"{s.text} {'is not' if neg_a else 'is'} {a.text}",
                            }
                        )

    # Interactive SVG nodes/arcs from the primary sentence (capped at 20 tokens for clean mobile rendering)
    first_sent = sentences[0] if sentences else doc
    raw_toks = [t for t in first_sent if not t.is_space][:20]
    idx_map = {t.i: idx for idx, t in enumerate(raw_toks)}

    dep_nodes = [
        {
            "idx": idx,
            "text": t.text,
            "pos": t.pos_ or "WORD",
            "dep": t.dep_ or "dep",
            "head": idx_map.get(t.head.i, idx),
            "is_root": t.head.i == t.i,
        }
        for idx, t in enumerate(raw_toks)
    ]

    dep_arcs = []
    for node in dep_nodes:
        if not node["is_root"] and node["head"] != node["idx"]:
            dep_arcs.append(
                {
                    "start": min(node["head"], node["idx"]),
                    "end": max(node["head"], node["idx"]),
                    "dir": "right" if node["idx"] > node["head"] else "left",
                    "label": node["dep"],
                    "from_idx": node["head"],
                    "to_idx": node["idx"],
                }
            )

    return dep_nodes, dep_arcs, triplets


def analyze_deep(
    text: str,
    rating: Optional[float] = None,
    category: str = "Smartphones",
    disabled_indices: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """Deep v2 NLP inspection with Leave-One-Out attribution and word perturbation."""
    cache = _ensure_models()
    cleaned = clean_text(text)
    if not cleaned:
        raise ValueError("Review text cannot be empty.")

    nlp = cache["nlp"]
    full_doc = nlp(cleaned[:1800])
    word_tokens = [t for t in full_doc if not t.is_space]
    disabled_set = set(disabled_indices or [])

    active_text = " ".join(t.text for idx, t in enumerate(word_tokens) if idx not in disabled_set).strip()
    if not active_text:
        active_text = cleaned

    roberta = _predict_roberta(active_text, cache)
    linear = _predict_linear(active_text, cache)
    vader = _predict_vader(active_text, cache)

    # Leave-One-Out Token Attribution using fast Linear probability delta (and RoBERTa delta on active words)
    bundle = cache.get("sent_bundle")
    sia: SentimentIntensityAnalyzer = cache["sia"]
    token_items: List[Dict[str, Any]] = []

    base_score = linear["score_signed"] if linear else vader["score_signed"]
    if bundle is not None and len(word_tokens) > 1:
        vec = bundle["vectorizer"]
        clf = bundle["classifier"]
        loo_texts: List[str] = []
        loo_map: List[int] = []
        for idx, tok in enumerate(word_tokens):
            if idx in disabled_set or tok.is_punct:
                continue
            masked = " ".join(t.text for j, t in enumerate(word_tokens) if j != idx and j not in disabled_set).strip()
            loo_texts.append(masked or ".")
            loo_map.append(idx)

        deltas: Dict[int, float] = {}
        if loo_texts:
            probs_batch = clf.predict_proba(vec.transform(loo_texts))
            for k, orig_idx in enumerate(loo_map):
                s_without = float(probs_batch[k][2] - probs_batch[k][0])
                deltas[orig_idx] = round(base_score - s_without, 4)
    else:
        deltas = {}

    for idx, tok in enumerate(word_tokens):
        val_lex = sia.lexicon.get(tok.text.lower(), 0.0)
        imp = deltas.get(idx, 0.0)
        if abs(imp) < 0.01 and abs(val_lex) >= 0.5 and idx not in disabled_set:
            imp = round(val_lex / 4.0, 4)
        token_items.append(
            {
                "idx": idx,
                "text": tok.text,
                "pos": tok.pos_ or "WORD",
                "dep": tok.dep_ or "dep",
                "disabled": idx in disabled_set,
                "is_punct": bool(tok.is_punct),
                "attribution": imp,
                "vader_valence": round(float(val_lex), 2) if val_lex else 0.0,
            }
        )

    # Contrastive Clause ABSA using RoBERTa ONNX when available (falling back cleanly to VADER)
    clauses_out: List[Dict[str, Any]] = []
    for sent in split_into_sentences(active_text):
        for cl in split_into_aspect_clauses(sent):
            rob_cl = _predict_roberta(cl, cache)
            vad_cl = _predict_vader(cl, cache)
            aspects = extract_aspects_from_sentence(cl, category=category)
            score_val = rob_cl["score_signed"] if rob_cl else vad_cl["score_signed"]
            label_val = rob_cl["label"] if rob_cl else vad_cl["label"]
            clauses_out.append(
                {
                    "clause": cl,
                    "label": label_val,
                    "score": round(float(score_val), 3),
                    "transformer_label": rob_cl["label"] if rob_cl else None,
                    "vader_compound": vad_cl["compound"],
                    "aspects": aspects,
                }
            )

    dep_nodes, dep_arcs, triplets = _extract_dependency_graph(active_text, cache)

    # Stylometry + Trained 40.5k Deceptive Review Detector
    sty_vec, sty_breakdown = _extract_stylometry_vector(active_text)
    fake_bundle = cache.get("fake_bundle")
    fake_prob = 0.0
    if fake_bundle is not None:
        X_fk = hstack([fake_bundle["vectorizer"].transform([active_text]), csr_matrix(sty_vec)])
        fake_prob = float(fake_bundle["classifier"].predict_proba(X_fk)[0][1])

    # Agreement & Rating-Sentiment Mismatch Check
    primary_model = roberta or linear or vader
    primary_lbl = primary_model["label"]
    disagreement = None
    if roberta and vader["label"] != roberta["label"]:
        disagreement = (
            f"Model divergence: RoBERTa Transformer classified this as {roberta['label']} "
            f"({roberta['confidence'] * 100:.1f}% conf.), whereas rule-based VADER classified it as "
            f"{vader['label']} (compound {vader['compound']:+.2f})."
        )

    rating_mismatch = None
    if rating is not None:
        if rating <= 2.0 and primary_lbl == "POSITIVE":
            rating_mismatch = (
                f"Contradiction flagged: User gave {rating:.1f}/5 stars, yet text sentiment is {primary_lbl}. "
                "Often indicates sarcasm or an accidental rating mismatch."
            )
        elif rating >= 4.0 and primary_lbl == "NEGATIVE":
            rating_mismatch = (
                f"Contradiction flagged: User gave {rating:.1f}/5 stars, yet text expresses {primary_lbl} complaints."
            )

    return {
        "active_text": active_text,
        "disabled_count": len(disabled_set),
        "category": category,
        "rating": rating,
        "primary_verdict": primary_lbl,
        "models": [m for m in (roberta, linear, vader) if m is not None],
        "disagreement": disagreement,
        "rating_mismatch": rating_mismatch,
        "tokens": token_items,
        "top_drivers": sorted(
            [t for t in token_items if not t["is_punct"] and not t["disabled"] and abs(t["attribution"]) > 0.005],
            key=lambda x: abs(x["attribution"]),
            reverse=True,
        )[:10],
        "clauses": clauses_out,
        "dependency_graph": {
            "nodes": dep_nodes,
            "arcs": dep_arcs,
            "triplets": triplets,
        },
        "authenticity": {
            "fake_probability": round(fake_prob, 4),
            "verdict": "Likely Synthetic / Template" if fake_prob >= 0.55 else ("Borderline Signals" if fake_prob >= 0.35 else "Authentic Human Review"),
            "stylometry": sty_breakdown,
        },
    }


def _db_conn() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"v2 database missing at {DB_PATH}. Run scripts/build_v2_corpus.py first.")
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def get_v2_overview() -> Dict[str, Any]:
    """Return verified corpus counts and benchmark metrics from disk."""
    stats: Dict[str, Any] = {"db_ready": DB_PATH.exists()}
    if DB_PATH.exists():
        conn = _db_conn()
        try:
            total = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
            prods = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            by_source = dict(conn.execute("SELECT source_corpus, COUNT(*) FROM reviews GROUP BY source_corpus").fetchall())
            cats = [
                {"category": r[0], "count": r[1]}
                for r in conn.execute("SELECT category, COUNT(*) as c FROM products GROUP BY category ORDER BY c DESC").fetchall()
            ]
            stats.update(
                {
                    "total_reviews": total,
                    "total_products": prods,
                    "by_source": by_source,
                    "categories": cats,
                }
            )
            prod_rows = conn.execute(
                """
                SELECT product_id, title, category, brand, price, review_count, avg_rating, verified_count, aspects_json
                FROM products
                WHERE review_count >= 15
                """
            ).fetchall()
            ranked = []
            for pr in prod_rows:
                asps = json.loads(pr["aspects_json"] or "{}")
                tm = sum(v.get("mentions", 0) for v in asps.values())
                pm = sum(v.get("positive", 0) for v in asps.values())
                nm = sum(v.get("negative", 0) for v in asps.values())
                nss = round(((pm - nm) / tm) * 100.0, 1) if tm > 0 else 0.0
                ver_pct = round((pr["verified_count"] / max(pr["review_count"], 1)) * 100.0, 1)
                comp = 0.45 * (pr["avg_rating"] / 5.0 * 100.0) + 0.40 * ((nss + 100.0) / 2.0) + 0.15 * ver_pct
                ranked.append(
                    {
                        "product_id": pr["product_id"],
                        "title": pr["title"],
                        "category": pr["category"],
                        "brand": pr["brand"],
                        "price": pr["price"],
                        "review_count": pr["review_count"],
                        "avg_rating": pr["avg_rating"],
                        "verified_pct": ver_pct,
                        "overall_nss": nss,
                        "_score": comp,
                    }
                )
            ranked.sort(key=lambda x: x["_score"], reverse=True)
            stats["spotlight"] = {
                "top_picks": [{k: v for k, v in item.items() if k != "_score"} for item in ranked[:3]],
                "watch_outs": [{k: v for k, v in item.items() if k != "_score"} for item in sorted(ranked, key=lambda x: (x["avg_rating"], x["overall_nss"]))[:3]],
            }
        finally:
            conn.close()

    benchmarks = None
    if BENCHMARKS_JSON.exists():
        benchmarks = json.loads(BENCHMARKS_JSON.read_text(encoding="utf-8"))

    return {"corpus": stats, "benchmarks": benchmarks}


def list_v2_products(category: Optional[str] = None, search: str = "", sort_by: str = "reviews") -> List[Dict[str, Any]]:
    conn = _db_conn()
    try:
        clauses = ["1=1"]
        params: List[Any] = []
        if category and category != "All":
            clauses.append("category = ?")
            params.append(category)
        if search.strip():
            clauses.append("(title LIKE ? OR brand LIKE ? OR product_id LIKE ?)")
            like = f"%{search.strip()}%"
            params.extend([like, like, like])
        order_sql = {
            "reviews": "review_count DESC",
            "rating": "avg_rating DESC, review_count DESC",
            "price_asc": "COALESCE(price, 999999) ASC",
        }.get(sort_by, "review_count DESC")
        rows = conn.execute(
            f"""
            SELECT product_id, title, category, brand, price, source_corpus, image_url,
                   review_count, avg_rating, verified_count, rating_hist_json, aspects_json
            FROM products
            WHERE {' AND '.join(clauses)}
            ORDER BY {order_sql}
            """,
            params,
        ).fetchall()

        result = []
        for r in rows:
            aspects = json.loads(r["aspects_json"])
            pos_sum = sum(v.get("positive", 0) for v in aspects.values())
            neg_sum = sum(v.get("negative", 0) for v in aspects.values())
            tot_m = sum(v.get("mentions", 0) for v in aspects.values())
            overall_nss = round(((pos_sum - neg_sum) / tot_m) * 100.0, 1) if tot_m > 0 else None
            result.append(
                {
                    "product_id": r["product_id"],
                    "title": r["title"],
                    "category": r["category"],
                    "brand": r["brand"],
                    "price": r["price"],
                    "source_corpus": r["source_corpus"],
                    "image_url": r["image_url"],
                    "review_count": r["review_count"],
                    "avg_rating": r["avg_rating"],
                    "verified_count": r["verified_count"],
                    "rating_hist": json.loads(r["rating_hist_json"]),
                    "aspects": aspects,
                    "overall_nss": overall_nss,
                }
            )
        return result
    finally:
        conn.close()


def get_v2_product_detail(product_id: str) -> Optional[Dict[str, Any]]:
    conn = _db_conn()
    try:
        r = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
        if not r:
            return None
        revs = conn.execute(
            """
            SELECT id, rating, sentiment_label, verified_purchase, helpful_votes, review_title, review_text
            FROM reviews
            WHERE product_id = ?
            ORDER BY helpful_votes DESC, length(review_text) DESC
            LIMIT 40
            """,
            (product_id,),
        ).fetchall()
        return {
            "product_id": r["product_id"],
            "title": r["title"],
            "category": r["category"],
            "brand": r["brand"],
            "price": r["price"],
            "source_corpus": r["source_corpus"],
            "image_url": r["image_url"],
            "review_count": r["review_count"],
            "avg_rating": r["avg_rating"],
            "verified_count": r["verified_count"],
            "rating_hist": json.loads(r["rating_hist_json"]),
            "aspects": json.loads(r["aspects_json"]),
            "clusters": json.loads(r["clusters_json"]),
            "aspect_quotes": json.loads(r["top_quotes_json"]),
            "sample_reviews": [dict(rv) for rv in revs],
        }
    finally:
        conn.close()


def _embed_minilm_batch(texts: List[str], cache: Dict[str, Any], batch_size: int = 32) -> np.ndarray:
    sess = cache.get("emb_sess")
    tok = cache.get("emb_tok")
    if sess is None or tok is None or not texts:
        return np.zeros((0, 384), dtype=np.float32)
    chunks = []
    for i in range(0, len(texts), batch_size):
        encs = tok.encode_batch(texts[i : i + batch_size])
        ids = np.array([e.ids for e in encs], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
        tids = np.zeros_like(ids)
        hidden = sess.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": tids})[0]
        m = mask[:, :, None].astype(np.float32)
        pooled = (hidden * m).sum(axis=1) / np.maximum(m.sum(axis=1), 1.0)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        chunks.append(pooled / np.maximum(norms, 1e-9))
    return np.vstack(chunks)


def ask_product_semantic(product_id: str, question: str, top_k: int = 4) -> Dict[str, Any]:
    """Answer a user question about a product using MiniLM dense cosine retrieval over its reviews."""
    q_clean = clean_text(question)
    if not q_clean:
        raise ValueError("Please enter a question.")

    cache = _ensure_models()
    conn = _db_conn()
    t0 = time.perf_counter()
    try:
        rows = conn.execute(
            "SELECT id, rating, verified_purchase, review_text FROM reviews WHERE product_id = ? ORDER BY length(review_text) DESC LIMIT 90",
            (product_id,),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return {"question": q_clean, "method": "MiniLM-ONNX Dense Retrieval", "latency_ms": 0.0, "matches": []}

    texts = [r["review_text"][:280] for r in rows]
    if cache.get("emb_sess") is not None:
        vecs = _embed_minilm_batch([q_clean, *texts], cache)
        q_vec = vecs[0]
        sims = vecs[1:] @ q_vec
        method = "MiniLM-L6-v2 ONNX Cosine Similarity"
    else:
        q_words = set(re.findall(r"[a-z]{3,}", q_clean.lower()))
        sims = np.array([len(q_words & set(re.findall(r"[a-z]{3,}", t.lower()))) / max(len(q_words), 1) for t in texts])
        method = "Lexical Fallback"

    top_indices = np.argsort(sims)[::-1][:top_k]
    matches = []
    for idx in top_indices:
        r = rows[int(idx)]
        matches.append(
            {
                "id": r["id"],
                "rating": float(r["rating"] or 4.0),
                "verified_purchase": bool(r["verified_purchase"]),
                "similarity": round(float(sims[int(idx)]), 3),
                "review_text": r["review_text"][:450],
            }
        )

    return {
        "question": q_clean,
        "method": method,
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "matches": matches,
    }


def search_v2_corpus(
    q: str = "",
    source: str = "",
    rating: Optional[int] = None,
    fake_filter: str = "all",
    verified_only: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    """Search 115k+ reviews via SQLite FTS5 + metadata filters."""
    conn = _db_conn()
    t0 = time.perf_counter()
    try:
        clauses = ["1=1"]
        params: List[Any] = []
        join_fts = ""
        if q.strip():
            # Quote search words safely for FTS5
            terms = [re.sub(r'[^A-Za-z0-9]', '', w) for w in q.strip().split()]
            fts_q = " ".join(f'"{t}"' for t in terms if t)
            if fts_q:
                join_fts = "JOIN reviews_fts ON reviews_fts.rowid = reviews.id"
                clauses.append("reviews_fts MATCH ?")
                params.append(fts_q)
        if source and source != "all":
            clauses.append("reviews.source_corpus = ?")
            params.append(source)
        if rating is not None:
            clauses.append("ROUND(reviews.rating) = ?")
            params.append(rating)
        if fake_filter == "fake":
            clauses.append("reviews.is_fake_label = 1")
        elif fake_filter == "authentic":
            clauses.append("(reviews.is_fake_label = 0 OR reviews.verified_purchase = 1)")
        if verified_only:
            clauses.append("reviews.verified_purchase = 1")

        where_sql = " AND ".join(clauses)
        total = conn.execute(f"SELECT COUNT(*) FROM reviews {join_fts} WHERE {where_sql}", params).fetchone()[0]
        offset = max(0, (page - 1) * page_size)
        rows = conn.execute(
            f"""
            SELECT reviews.id, reviews.product_id, reviews.product_title, reviews.category,
                   reviews.source_corpus, reviews.rating, reviews.sentiment_label,
                   reviews.is_fake_label, reviews.verified_purchase, reviews.helpful_votes,
                   reviews.review_title, reviews.review_text
            FROM reviews {join_fts}
            WHERE {where_sql}
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "total": int(total),
            "page": page,
            "page_size": page_size,
            "query_ms": elapsed_ms,
            "items": [dict(r) for r in rows],
        }
    finally:
        conn.close()


def compare_v2_products(product_ids: List[str]) -> Dict[str, Any]:
    """Compare 2-3 products inside the same category with statistical gates."""
    if len(product_ids) < 2 or len(product_ids) > 3:
        raise ValueError("Select 2 or 3 products to compare.")

    items = [get_v2_product_detail(pid) for pid in product_ids]
    if any(x is None for x in items):
        raise ValueError("One or more selected products were not found.")

    prods = [x for x in items if x is not None]
    categories = {p["category"] for p in prods}
    if len(categories) > 1:
        return {
            "valid": False,
            "reason": f"Mixed categories selected ({', '.join(sorted(categories))}). Compare products within the same hardware category.",
            "products": prods,
        }

    # Compute aspect matrix and statistical gates
    all_aspects = sorted({asp for p in prods for asp in p["aspects"].keys()})
    aspect_matrix = []
    for asp in all_aspects:
        entries = {}
        min_mentions = math.inf
        best_pid = None
        best_nss = -999.0
        for p in prods:
            st = p["aspects"].get(asp)
            m = int(st.get("mentions", 0)) if st else 0
            nss = float(st.get("nss", 0.0)) if st else None
            min_mentions = min(min_mentions, m)
            entries[p["product_id"]] = {"mentions": m, "nss": nss}
            if nss is not None and nss > best_nss:
                best_nss = nss
                best_pid = p["product_id"]
        gated_winner = best_pid if min_mentions >= 3 else None
        aspect_matrix.append(
            {
                "aspect": asp,
                "scores": entries,
                "winner_id": gated_winner,
                "insufficient_evidence": min_mentions < 3,
            }
        )

    scored = []
    min_reviews = min(p["review_count"] for p in prods)
    max_reviews = max(p["review_count"] for p in prods)
    for p in prods:
        tot_m = sum(v.get("mentions", 0) for v in p["aspects"].values())
        pos_m = sum(v.get("positive", 0) for v in p["aspects"].values())
        neg_m = sum(v.get("negative", 0) for v in p["aspects"].values())
        nss = ((pos_m - neg_m) / tot_m * 100.0) if tot_m > 0 else 0.0
        comp_score = 0.40 * (p["avg_rating"] / 5.0 * 100.0) + 0.45 * ((nss + 100.0) / 2.0) + 0.15 * (p["verified_count"] / max(p["review_count"], 1) * 100.0)
        scored.append({"product_id": p["product_id"], "title": p["title"], "composite_score": round(comp_score, 2), "overall_nss": round(nss, 1)})

    scored.sort(key=lambda x: x["composite_score"], reverse=True)
    margin = round(scored[0]["composite_score"] - scored[1]["composite_score"], 2)

    if min_reviews < 10:
        verdict = "Too close to call (sample size < 10 reviews)"
        winner_id = None
    elif min_reviews < 30 and max_reviews / max(min_reviews, 1) >= 4.0:
        verdict = "Too close to call (severe review volume imbalance)"
        winner_id = None
    elif margin <= 2.5:
        verdict = f"Statistical tie (margin {margin} pts <= 2.5 threshold)"
        winner_id = None
    else:
        verdict = f"{scored[0]['title']} leads by +{margin} composite pts"
        winner_id = scored[0]["product_id"]

    return {
        "valid": True,
        "verdict": verdict,
        "winner_id": winner_id,
        "margin": margin,
        "leaderboard": scored,
        "aspect_matrix": aspect_matrix,
        "products": prods,
    }


def _estimate_fake_share(reviews: List[Dict[str, Any]], cache: Dict[str, Any]) -> Tuple[float, float]:
    """Estimate average fake probability (%) and flagged review share (%) across sample reviews."""
    if not reviews:
        return 0.0, 0.0
    fake_bundle = cache.get("fake_bundle")
    probs: List[float] = []
    for rv in reviews[:25]:
        txt = clean_text(str(rv.get("review_text") or ""))
        if not txt:
            continue
        p = 0.12
        if fake_bundle is not None:
            sty_vec, _ = _extract_stylometry_vector(txt)
            X_fk = hstack([fake_bundle["vectorizer"].transform([txt]), csr_matrix(sty_vec)])
            p = float(fake_bundle["classifier"].predict_proba(X_fk)[0][1])
        probs.append(p)
    if not probs:
        return 0.0, 0.0
    avg_pct = round((sum(probs) / len(probs)) * 100.0, 1)
    flagged_pct = round((sum(1 for p in probs if p >= 0.55) / len(probs)) * 100.0, 1)
    return avg_pct, flagged_pct


def synthesize_buy_verdict(
    product_id: str,
    dealbreakers: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate a plain-English Buy / Wait / Skip verdict grounded in corpus reviews & user rules."""
    detail = get_v2_product_detail(product_id)
    if not detail:
        raise ValueError("Product not found.")

    cache = _ensure_models()
    aspects = detail.get("aspects") or {}
    samples = detail.get("sample_reviews") or []

    tot_m = sum(v.get("mentions", 0) for v in aspects.values())
    pos_m = sum(v.get("positive", 0) for v in aspects.values())
    neg_m = sum(v.get("negative", 0) for v in aspects.values())
    overall_nss = round(((pos_m - neg_m) / tot_m) * 100.0, 1) if tot_m > 0 else 0.0
    verified_pct = round((detail["verified_count"] / max(detail["review_count"], 1)) * 100.0, 1)
    avg_fake_pct, flagged_fake_pct = _estimate_fake_share(samples, cache)

    ranked_aspects = [
        {"aspect": name, "mentions": int(st.get("mentions", 0)), "nss": float(st.get("nss", 0.0))}
        for name, st in aspects.items()
        if int(st.get("mentions", 0)) >= 2
    ]
    strengths = sorted([a for a in ranked_aspects if a["nss"] >= 15], key=lambda x: (x["nss"], x["mentions"]), reverse=True)[:3]
    weaknesses = sorted([a for a in ranked_aspects if a["nss"] < 20], key=lambda x: (x["nss"], -x["mentions"]))[:3]

    # Check user-configured dealbreaker rules
    rules = dealbreakers or {}
    dealbreaker_hits: List[str] = []
    min_rating = float(rules.get("min_rating") or 0.0)
    if min_rating > 0 and detail["avg_rating"] < min_rating:
        dealbreaker_hits.append(f"Average rating {detail['avg_rating']:.2f} is below your {min_rating:.1f} minimum.")

    max_fake = rules.get("max_fake_pct")
    if max_fake is not None and float(max_fake) > 0 and avg_fake_pct > float(max_fake):
        dealbreaker_hits.append(f"Estimated bot/hype risk ({avg_fake_pct:.0f}%) exceeds your {float(max_fake):.0f}% limit.")

    min_nss = rules.get("min_overall_nss")
    if min_nss is not None and overall_nss < float(min_nss):
        dealbreaker_hits.append(f"Net feature sentiment ({overall_nss:+.0f}) is below your {float(min_nss):+.0f} rule.")

    banned_kws = [str(k).strip().lower() for k in (rules.get("banned_keywords") or []) if str(k).strip()]
    if banned_kws and samples:
        combined_neg = " ".join(
            str(rv.get("review_text") or "").lower()
            for rv in samples
            if float(rv.get("rating") or 5) <= 3.0
        )
        for kw in banned_kws[:12]:
            hits = combined_neg.count(kw)
            if hits >= 2 or (hits >= 1 and detail["avg_rating"] < 4.2):
                dealbreaker_hits.append(f"Negative buyer reviews mention dealbreaker keyword '{kw}' ({hits} match{'es' if hits != 1 else ''}).")

    # Find better same-category alternative from local DB
    peers = list_v2_products(category=detail["category"], sort_by="rating")
    alternative = None
    for peer in peers:
        if peer["product_id"] == product_id or peer["review_count"] < 15:
            continue
        p_nss = peer.get("overall_nss")
        if p_nss is not None and (p_nss > overall_nss + 4.0 or peer["avg_rating"] > detail["avg_rating"] + 0.15):
            alternative = {
                "product_id": peer["product_id"],
                "title": peer["title"],
                "brand": peer["brand"],
                "avg_rating": peer["avg_rating"],
                "overall_nss": p_nss,
                "review_count": peer["review_count"],
                "price": peer.get("price"),
            }
            break

    # Core Buy / Wait / Skip decision
    if dealbreaker_hits or detail["avg_rating"] < 3.6 or overall_nss < 5.0 or avg_fake_pct >= 40.0:
        action = "SKIP"
        headline = "Skip or check alternatives before buying"
    elif detail["avg_rating"] >= 4.25 and overall_nss >= 22.0 and verified_pct >= 60.0 and avg_fake_pct < 28.0:
        action = "BUY"
        headline = f"Strong buy in {detail['category']} backed by verified owners"
    else:
        action = "WAIT & CHECK"
        headline = "Solid option with trade-offs — read the flagged complaints first"

    reasons: List[str] = [
        f"{verified_pct:.0f}% verified buyers across {detail['review_count']:,} reviews (avg {detail['avg_rating']:.2f} stars, net sentiment {overall_nss:+.1f}).",
        f"Estimated fake/hype probability averages {avg_fake_pct:.1f}% ({flagged_fake_pct:.0f}% of sampled reviews look template-heavy).",
    ]
    if strengths:
        top_s = ", ".join(f"{s['aspect']} ({s['nss']:+.0f})" for s in strengths[:2])
        reasons.append(f"Buyers praise {top_s}.")
    if weaknesses:
        top_w = ", ".join(f"{w['aspect']} ({w['nss']:+.0f})" for w in weaknesses[:2])
        reasons.append(f"Watch out for recurring issues in {top_w}.")
    if dealbreaker_hits:
        reasons.append(dealbreaker_hits[0])

    # Pick concise positive & warning quotes
    pos_quote = next(
        (rv["review_text"] for rv in samples if rv.get("verified_purchase") and float(rv.get("rating") or 0) >= 4.0 and len(rv.get("review_text", "")) >= 40),
        None,
    )
    warn_quote = next(
        (rv["review_text"] for rv in samples if float(rv.get("rating") or 5) <= 2.5 and len(rv.get("review_text", "")) >= 40),
        None,
    )

    summary_text = " ".join(reasons[:3])
    synthesis_mode = "corpus-grounded"

    # Optional LLM polish only if user explicitly configured OPENAI_API_KEY
    openai_key = get_secret("OPENAI_API_KEY", "").strip()
    if openai_key:
        try:
            import httpx
            prompt = (
                f"Write a crisp 2-sentence buyer recommendation for '{detail['title']}' "
                f"Verdict={action}. Facts: {' '.join(reasons)}"
            )
            r = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {openai_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 110,
                    "temperature": 0.2,
                },
                timeout=3.0,
            )
            if r.status_code == 200:
                ai_txt = (r.json().get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
                if ai_txt:
                    summary_text = ai_txt
                    synthesis_mode = "ai-synthesized"
        except Exception:
            pass

    return {
        "product_id": product_id,
        "action": action,
        "headline": headline,
        "summary": summary_text,
        "synthesis_mode": synthesis_mode,
        "verified_pct": verified_pct,
        "overall_nss": overall_nss,
        "avg_fake_pct": avg_fake_pct,
        "flagged_fake_pct": flagged_fake_pct,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "reasons": reasons,
        "dealbreaker_hits": dealbreaker_hits,
        "passes_rules": len(dealbreaker_hits) == 0,
        "positive_quote": pos_quote,
        "warning_quote": warn_quote,
        "alternative": alternative,
    }


def _workspace_fallback_path() -> Path:
    return BASE_DIR / "data" / "v2_workspace.json"


def _ensure_workspace_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS user_workspace (
            user_key TEXT PRIMARY KEY,
            saved_items_json TEXT NOT NULL DEFAULT '[]',
            shortlist_json TEXT NOT NULL DEFAULT '[]',
            dealbreakers_json TEXT NOT NULL DEFAULT '{}',
            updated_at REAL NOT NULL DEFAULT 0
        )
        """
    )
    conn.commit()


def get_v2_workspace(user_key: str) -> Dict[str, Any]:
    clean_key = (user_key or "").strip().lower() or "guest"
    if DB_PATH.exists():
        conn = _db_conn()
        try:
            _ensure_workspace_table(conn)
            row = conn.execute(
                "SELECT saved_items_json, shortlist_json, dealbreakers_json, updated_at FROM user_workspace WHERE user_key = ?",
                (clean_key,),
            ).fetchone()
            if row:
                return {
                    "saved_items": json.loads(row["saved_items_json"]),
                    "shortlist": json.loads(row["shortlist_json"]),
                    "dealbreakers": json.loads(row["dealbreakers_json"]),
                    "updated_at": row["updated_at"],
                    "backend": "sqlite",
                }
        finally:
            conn.close()

    fb = _workspace_fallback_path()
    if fb.exists():
        try:
            all_ws = json.loads(fb.read_text(encoding="utf-8"))
            if clean_key in all_ws:
                return {**all_ws[clean_key], "backend": "json"}
        except Exception:
            pass
    return {"saved_items": [], "shortlist": [], "dealbreakers": {}, "updated_at": 0, "backend": "empty"}


def save_v2_workspace(
    user_key: str,
    saved_items: List[Any],
    shortlist: List[str],
    dealbreakers: Dict[str, Any],
) -> Dict[str, Any]:
    clean_key = (user_key or "").strip().lower() or "guest"
    now = time.time()
    s_items = saved_items[:30]
    s_list = list(dict.fromkeys(str(x) for x in shortlist if x))[:40]
    rules = dict(dealbreakers or {})

    if DB_PATH.exists():
        conn = _db_conn()
        try:
            _ensure_workspace_table(conn)
            conn.execute(
                """
                INSERT INTO user_workspace (user_key, saved_items_json, shortlist_json, dealbreakers_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_key) DO UPDATE SET
                    saved_items_json=excluded.saved_items_json,
                    shortlist_json=excluded.shortlist_json,
                    dealbreakers_json=excluded.dealbreakers_json,
                    updated_at=excluded.updated_at
                """,
                (clean_key, json.dumps(s_items), json.dumps(s_list), json.dumps(rules), now),
            )
            conn.commit()
            return {"saved_items": s_items, "shortlist": s_list, "dealbreakers": rules, "updated_at": now, "backend": "sqlite"}
        finally:
            conn.close()

    fb = _workspace_fallback_path()
    fb.parent.mkdir(parents=True, exist_ok=True)
    all_ws: Dict[str, Any] = {}
    if fb.exists():
        try:
            all_ws = json.loads(fb.read_text(encoding="utf-8"))
        except Exception:
            all_ws = {}
    all_ws[clean_key] = {"saved_items": s_items, "shortlist": s_list, "dealbreakers": rules, "updated_at": now}
    fb.write_text(json.dumps(all_ws, indent=2), encoding="utf-8")
    return {**all_ws[clean_key], "backend": "json"}


_AMZ_BOILERPLATE_RE = re.compile(
    r"^(?:Reviewed in .+ on .+|Verified Purchase|Format:.*|Color:.*|Size:.*|Style:.*|"
    r"\d+\s+people?\s+found\s+this\s+helpful|One person found this helpful|Helpful|Report|Read more|READ MORE|Certified Buyer.*)$",
    re.IGNORECASE,
)


def parse_raw_reviews_blob(raw_text: str) -> Dict[str, Any]:
    """Smart parser for raw copy-pasted Amazon/Flipkart review blocks or pipe-delimited lines."""
    src = (raw_text or "").strip()
    if not src:
        return {"detected_format": "empty", "items": []}

    # 1. Amazon copy-paste format ("5.0 out of 5 stars" markers)
    amz_pat = re.compile(r"([1-5](?:\.\d+)?)\s+out of\s+5\s+stars", re.IGNORECASE)
    amz_matches = list(amz_pat.finditer(src))
    if amz_matches:
        items: List[Dict[str, Any]] = []
        for idx, m in enumerate(amz_matches[:100]):
            rating_val = round(min(max(float(m.group(1)), 1.0), 5.0), 1)
            start = m.end()
            end = amz_matches[idx + 1].start() if idx + 1 < len(amz_matches) else len(src)
            block = src[start:end]
            verified = bool(re.search(r"Verified Purchase", block, re.IGNORECASE))
            clean_lines = []
            for raw_line in block.splitlines():
                ln = raw_line.strip()
                if not ln or _AMZ_BOILERPLATE_RE.match(ln):
                    continue
                clean_lines.append(ln)
            body = " ".join(clean_lines).strip()
            if len(body) >= 10:
                items.append({"text": body[:3000], "rating": rating_val, "verified_purchase": verified})
        if items:
            return {"detected_format": "Amazon copy-paste", "items": items}

    # 2. Flipkart copy-paste format ("4★" or standalone rating digit lines + "Certified Buyer")
    fk_pat = re.compile(r"(?:^|\n)\s*([1-5](?:\.\d+)?)\s*★", re.MULTILINE)
    fk_matches = list(fk_pat.finditer(src))
    if fk_matches:
        items = []
        for idx, m in enumerate(fk_matches[:100]):
            rating_val = round(min(max(float(m.group(1)), 1.0), 5.0), 1)
            start = m.end()
            end = fk_matches[idx + 1].start() if idx + 1 < len(fk_matches) else len(src)
            block = src[start:end]
            verified = bool(re.search(r"Certified Buyer", block, re.IGNORECASE))
            clean_lines = [
                ln.strip()
                for ln in block.splitlines()
                if ln.strip() and not _AMZ_BOILERPLATE_RE.match(ln.strip())
            ]
            body = " ".join(clean_lines).strip()
            if len(body) >= 10:
                items.append({"text": body[:3000], "rating": rating_val, "verified_purchase": verified})
        if items:
            return {"detected_format": "Flipkart copy-paste", "items": items}

    # 3. Pipe-delimited lines ("5| Review...") or line-separated reviews
    lines = [ln.strip() for ln in src.splitlines() if ln.strip()]
    pipe_count = sum(1 for ln in lines if re.match(r"^[1-5](?:\.\d+)?\s*\|", ln))
    if pipe_count > 0 or len(lines) > 1:
        items = []
        for ln in lines[:100]:
            pm = re.match(r"^([1-5](?:\.\d+)?)\s*\|\s*(.+)$", ln)
            if pm:
                items.append({"rating": round(float(pm.group(1)), 1), "text": pm.group(2).strip()[:3000]})
            elif not _AMZ_BOILERPLATE_RE.match(ln) and len(ln) >= 8:
                items.append({"rating": None, "text": ln[:3000]})
        if items:
            fmt = "Rating|Text list" if pipe_count > 0 else "Line-by-line paste"
            return {"detected_format": fmt, "items": items}

    # 4. Single review fallback
    return {"detected_format": "Single block", "items": [{"rating": None, "text": src[:3000]}]}


def fetch_product_reviews_live(
    url_or_asin: str,
    domain: str = "com",
    max_reviews: int = 20,
) -> Dict[str, Any]:
    """Fetch public product reviews via AmazonReviewScraper with calm anti-bot fallback guidance."""
    from scraper.amazon_scraper import AmazonReviewScraper

    asin = AmazonReviewScraper.extract_asin(url_or_asin or "")
    if not asin:
        return {
            "success": False,
            "message": "Enter a valid Amazon product URL or 10-character ASIN (e.g. B09XS7JWHH).",
        }

    clean_domain = domain if domain in {"com", "in", "co.uk", "de", "ca"} else "com"
    try:
        scraper = AmazonReviewScraper(delay_range=(0.2, 0.5))
        raw_reviews = scraper.scrape_product_reviews(asin, max_pages=2, domain=clean_domain)
    except Exception:
        raw_reviews = []

    if not raw_reviews:
        return {
            "success": False,
            "asin": asin,
            "message": f"Storefront blocked automated fetch for ASIN {asin} (CAPTCHA or rate limit). Open the page in your browser, copy-paste the reviews into Smart Paste, or use the Chrome Extension!",
        }

    items = []
    for rv in raw_reviews[:max_reviews]:
        txt = clean_text(str(rv.get("text") or ""))
        if not txt:
            continue
        rating_raw = rv.get("rating")
        try:
            rating_val = float(rating_raw) if rating_raw is not None else None
        except Exception:
            rating_val = None
        items.append(
            {
                "text": txt[:3000],
                "rating": rating_val,
                "title": str(rv.get("title") or "").strip() or None,
                "verified_purchase": bool(rv.get("verified_purchase", False)),
            }
        )

    if not items:
        return {
            "success": False,
            "asin": asin,
            "message": f"No readable reviews returned for ASIN {asin}. Try Smart Paste instead.",
        }

    return {"success": True, "asin": asin, "items": items}
