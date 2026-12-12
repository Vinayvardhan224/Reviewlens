"""Build the ReviewLens v2 multi-corpus SQLite FTS5 index, ONNX model cache, and trained ML models.

Sources (all public HuggingFace datasets):
1. rkf2778/amazon_reviews_mobile_electronics (~70k+ real Amazon Mobile Electronics reviews)
2. debolut/amazon-reviews-2023-sampled-electronics (7,109 Amazon 2023 Electronics reviews w/ prices & brands)
3. theArijitDas/Fake-Reviews-Dataset (40,526 real vs generated e-commerce reviews)
4. gyoungjr/amazon-electronics-reviews (86,932 balanced 1-5 star Amazon Electronics reviews for ML training)
5. stanfordnlp/sst2 (872 validation sentences for Transformer vs Linear vs VADER benchmark)
"""

from __future__ import annotations

import html
import json
import math
import re
import shutil
import sqlite3
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import onnxruntime as ort
import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download
from nltk.sentiment import SentimentIntensityAnalyzer
from scipy.sparse import csr_matrix, hstack
from sklearn.decomposition import TruncatedSVD
from sklearn.cluster import MiniBatchKMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from tokenizers import Tokenizer

import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.aspect_analysis import analyze_reviews_aspects

DB_PATH = ROOT / "data" / "reviewlens_v2.db"
MODELS_DIR = ROOT / "models"
ONNX_DIR = MODELS_DIR / "onnx"
RESULTS_PATH = ROOT / "results" / "v2_benchmarks.json"

FIRST_PERSON_WORDS = {"i", "me", "my", "mine", "myself", "we", "our", "us", "ours"}


def clean_html_text(text: Any) -> str:
    if text is None or (isinstance(text, float) and math.isnan(text)):
        return ""
    s = html.unescape(str(text))
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def extract_stylometry_batch(texts: List[str]) -> np.ndarray:
    """Compute 9 linguistic stylometry features per review for deceptive review detection."""
    feats = np.zeros((len(texts), 9), dtype=np.float32)
    for i, text in enumerate(texts):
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
        feats[i] = [
            min(n_words / 200.0, 1.5),
            min(n_chars / 1000.0, 1.5),
            min(avg_wlen / 10.0, 1.5),
            ttr,
            upper_ratio * 5.0,
            exclam,
            fp_ratio * 3.0,
            digit_ratio * 5.0,
            rep_ratio,
        ]
    return feats


def infer_hardware_category(title: str, raw_cat: str = "") -> str:
    t = f"{title} {raw_cat}".lower()
    if any(k in t for k in ("earbud", "headphone", "speaker", "audio", "soundbar", "bluetooth speaker", "echo dot")):
        return "Audio & Speakers"
    if any(k in t for k in ("camera", "dashcam", "webcam", "lens", "recorder", "tripod", "gopro")):
        return "Cameras & Optics"
    if any(k in t for k in ("tablet", "fire tv", "laptop", "chromebook", "macbook", "kindle", "monitor")):
        return "Tablets & Streaming"
    if any(k in t for k in ("power bank", "battery", "charger", "easypak", "backup external", "car charger")):
        return "Power & Charging"
    if any(k in t for k in ("screen protector", "case", "cover", "mount", "holder", "stylus")):
        return "Protection & Mounts"
    return "Cables & Electronics"


def cache_onnx_models() -> Tuple[Path, Path]:
    """Copy quantized RoBERTa 3-class sentiment & MiniLM embedding ONNX assets into models/onnx/."""
    sent_dir = ONNX_DIR / "roberta_sentiment"
    emb_dir = ONNX_DIR / "minilm_embed"
    sent_dir.mkdir(parents=True, exist_ok=True)
    emb_dir.mkdir(parents=True, exist_ok=True)

    for repo, target_dir, files in [
        ("Xenova/twitter-roberta-base-sentiment-latest", sent_dir, ["onnx/model_quantized.onnx", "tokenizer.json", "config.json"]),
        ("Xenova/all-MiniLM-L6-v2", emb_dir, ["onnx/model_quantized.onnx", "tokenizer.json", "config.json"]),
    ]:
        for f in files:
            try:
                src = hf_hub_download(repo, f, repo_type="model")
                dst = target_dir / Path(f).name
                if not dst.exists():
                    shutil.copy2(src, dst)
            except Exception as e:
                print(f"[warn] optional file {repo}/{f}: {e}")
    return sent_dir, emb_dir


def run_roberta_onnx_batch(sent_dir: Path, texts: List[str], max_len: int = 128, batch_size: int = 32) -> List[int]:
    """Run quantized 3-class RoBERTa sentiment inference (0=negative, 1=neutral, 2=positive)."""
    sess = ort.InferenceSession(str(sent_dir / "model_quantized.onnx"), providers=["CPUExecutionProvider"])
    tok = Tokenizer.from_file(str(sent_dir / "tokenizer.json"))
    tok.enable_truncation(max_length=max_len)
    tok.enable_padding(pad_id=1, pad_token="<pad>")
    preds: List[int] = []
    for i in range(0, len(texts), batch_size):
        chunk = texts[i : i + batch_size]
        encs = tok.encode_batch(chunk)
        ids = np.array([e.ids for e in encs], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
        logits = sess.run(None, {"input_ids": ids, "attention_mask": mask})[0]
        preds.extend(int(x) for x in np.argmax(logits, axis=1))
    return preds


def build_sqlite_and_clusters(
    df_mob: pd.DataFrame,
    df_2023: pd.DataFrame,
    df_fake: pd.DataFrame,
    emb_dir: Path,
) -> Dict[str, Any]:
    """Populate data/reviewlens_v2.db with FTS5 index, rich real products, and precomputed 2D clusters."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")

    conn.executescript(
        """
        CREATE TABLE products (
            product_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            brand TEXT,
            price REAL,
            source_corpus TEXT NOT NULL,
            image_url TEXT,
            review_count INTEGER NOT NULL,
            avg_rating REAL NOT NULL,
            verified_count INTEGER NOT NULL,
            rating_hist_json TEXT NOT NULL,
            aspects_json TEXT NOT NULL,
            clusters_json TEXT NOT NULL,
            top_quotes_json TEXT NOT NULL
        );

        CREATE TABLE reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id TEXT,
            product_title TEXT,
            category TEXT NOT NULL,
            source_corpus TEXT NOT NULL,
            rating REAL,
            sentiment_label TEXT,
            is_fake_label INTEGER,
            verified_purchase INTEGER DEFAULT 0,
            helpful_votes INTEGER DEFAULT 0,
            review_title TEXT,
            review_text TEXT NOT NULL
        );

        CREATE INDEX idx_reviews_product ON reviews(product_id);
        CREATE INDEX idx_reviews_source ON reviews(source_corpus);
        CREATE INDEX idx_reviews_category ON reviews(category);
        CREATE INDEX idx_reviews_rating ON reviews(rating);

        CREATE VIRTUAL TABLE reviews_fts USING fts5(
            review_text,
            review_title,
            product_title,
            content='reviews',
            content_rowid='id'
        );
        """
    )

    sia = SentimentIntensityAnalyzer()
    rows_to_insert: List[Tuple] = []

    # 1. Amazon Electronics 2023 (7,109 rows with price/brand/image)
    for r in df_2023.itertuples(index=False):
        txt = clean_html_text(r.review_text)
        if len(txt) < 12:
            continue
        title_clean = clean_html_text(r.product_title)[:180] or "Amazon Electronics Item"
        cat = infer_hardware_category(title_clean, str(getattr(r, "product_categories", "") or ""))
        rating = float(r.rating) if pd.notna(r.rating) else 4.0
        s_lbl = "positive" if rating >= 4 else ("negative" if rating <= 2 else "neutral")
        rows_to_insert.append(
            (
                str(r.parent_asin),
                title_clean,
                cat,
                "amazon_2023",
                rating,
                s_lbl,
                None,
                int(getattr(r, "verified_purchase", 0) or 0),
                int(getattr(r, "helpful_vote", 0) or 0),
                clean_html_text(getattr(r, "review_title", "")),
                txt[:2500],
            )
        )

    # 2. Amazon Mobile Electronics (~70k+ rows)
    for r in df_mob.itertuples(index=False):
        txt = clean_html_text(r.review_body)
        if len(txt) < 12:
            continue
        title_clean = clean_html_text(r.product_title)[:180] or "Mobile Electronics Item"
        cat = infer_hardware_category(title_clean)
        rating = float(r.star_rating) if pd.notna(r.star_rating) else 4.0
        s_lbl = str(getattr(r, "star_rating_label", "") or "").lower() or ("positive" if rating >= 4 else ("negative" if rating <= 2 else "neutral"))
        rows_to_insert.append(
            (
                str(r.product_id),
                title_clean,
                cat,
                "amazon_mobile_electronics",
                rating,
                s_lbl,
                None,
                1,
                0,
                "",
                txt[:2500],
            )
        )

    # 3. Fake Reviews Corpus (40,526 rows)
    for idx, r in enumerate(df_fake.itertuples(index=False)):
        txt = clean_html_text(r.text)
        if len(txt) < 12:
            continue
        raw_cat = str(r.category or "General").replace("_", " ")
        rating = float(r.rating) if pd.notna(r.rating) else 5.0
        lbl = int(r.label)
        s_lbl = "positive" if rating >= 4 else ("negative" if rating <= 2 else "neutral")
        rows_to_insert.append(
            (
                f"FAKECORPUS_{raw_cat[:12].upper()}",
                f"{raw_cat} Authenticity Sample",
                raw_cat,
                "fake_reviews_40k",
                rating,
                s_lbl,
                lbl,
                0,
                0,
                "",
                txt[:2500],
            )
        )

    conn.executemany(
        """
        INSERT INTO reviews (
            product_id, product_title, category, source_corpus, rating,
            sentiment_label, is_fake_label, verified_purchase, helpful_votes,
            review_title, review_text
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )
    conn.execute("INSERT INTO reviews_fts(reviews_fts) VALUES('rebuild');")

    # Select Top 42 rich real products (mix of 2023 Electronics w/ prices and top Mobile Electronics)
    top_2023 = (
        df_2023.assign(review_text_clean=df_2023["review_text"].map(clean_html_text))
        .query("review_text_clean.str.len() >= 15")
        .groupby("parent_asin")
        .agg(
            title=("product_title", "first"),
            brand=("product_brand", "first"),
            price=("product_price", "median"),
            categories=("product_categories", "first"),
            image_url=("image_url", "first"),
            cnt=("review_text_clean", "count"),
        )
        .sort_values("cnt", ascending=False)
        .head(14)
    )
    top_mob = (
        df_mob.assign(review_text_clean=df_mob["review_body"].map(clean_html_text))
        .query("review_text_clean.str.len() >= 15")
        .groupby("product_id")
        .agg(
            title=("product_title", "first"),
            cnt=("review_text_clean", "count"),
        )
        .sort_values("cnt", ascending=False)
        .head(28)
    )

    # Precompute MiniLM embeddings + 2D semantic clusters for selected rich catalog products
    emb_sess = ort.InferenceSession(str(emb_dir / "model_quantized.onnx"), providers=["CPUExecutionProvider"])
    emb_tok = Tokenizer.from_file(str(emb_dir / "tokenizer.json"))
    emb_tok.enable_truncation(max_length=96)
    emb_tok.enable_padding(pad_id=0, pad_token="[PAD]")

    def embed_texts(texts: List[str], batch_size: int = 32) -> np.ndarray:
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        chunks = []
        for i in range(0, len(texts), batch_size):
            encs = emb_tok.encode_batch(texts[i : i + batch_size])
            ids = np.array([e.ids for e in encs], dtype=np.int64)
            mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
            tids = np.zeros_like(ids)
            hidden = emb_sess.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": tids})[0]
            m = mask[:, :, None].astype(np.float32)
            pooled = (hidden * m).sum(axis=1) / np.maximum(m.sum(axis=1), 1.0)
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            chunks.append(pooled / np.maximum(norms, 1e-9))
        return np.vstack(chunks)

    catalog_candidates: List[Dict[str, Any]] = []
    for asin, row in top_2023.iterrows():
        catalog_candidates.append(
            {
                "product_id": str(asin),
                "title": clean_html_text(row["title"])[:160],
                "category": infer_hardware_category(str(row["title"]), str(row["categories"] or "")),
                "brand": str(row["brand"] or "").strip() or clean_html_text(row["title"]).split()[0],
                "price": float(row["price"]) if pd.notna(row["price"]) else None,
                "source_corpus": "amazon_2023",
                "image_url": str(row["image_url"] or ""),
            }
        )
    for pid, row in top_mob.iterrows():
        if any(c["product_id"] == str(pid) for c in catalog_candidates):
            continue
        t_clean = clean_html_text(row["title"])[:160]
        catalog_candidates.append(
            {
                "product_id": str(pid),
                "title": t_clean,
                "category": infer_hardware_category(t_clean),
                "brand": t_clean.split()[0] if t_clean else "Generic",
                "price": None,
                "source_corpus": "amazon_mobile_electronics",
                "image_url": "",
            }
        )

    absa_cat_map = {
        "Audio & Speakers": "Headphones",
        "Cameras & Optics": "Cameras",
        "Tablets & Streaming": "Laptops",
        "Power & Charging": "Smartphones",
        "Protection & Mounts": "Smartphones",
        "Cables & Electronics": "Smartphones",
    }

    product_rows = []
    for cand in catalog_candidates:
        pid = cand["product_id"]
        revs = pd.read_sql_query(
            "SELECT id, rating, verified_purchase, review_text FROM reviews WHERE product_id = ? ORDER BY length(review_text) DESC",
            conn,
            params=(pid,),
        )
        if len(revs) < 20:
            continue

        ratings = revs["rating"].fillna(4.0).astype(float).tolist()
        hist = {str(s): int(sum(1 for r in ratings if round(r) == s)) for s in range(1, 6)}
        avg_r = round(float(np.mean(ratings)), 2)
        ver_cnt = int(revs["verified_purchase"].sum())

        # Aspect breakdown using taxonomy mapped from category
        tax_cat = absa_cat_map.get(cand["category"], "Smartphones")
        sample_for_absa = revs.head(220).copy()
        sample_for_absa["review_id"] = sample_for_absa["id"].astype(str)
        res_aspects = analyze_reviews_aspects(sample_for_absa, category=tax_cat)
        aspects_summary = {}
        aspect_quotes: Dict[str, List[Dict[str, Any]]] = {}
        for info in res_aspects.get("aspects", []):
            asp = str(info.get("category", ""))
            tot = int(info.get("mentions", 0))
            if not asp or tot == 0:
                continue
            pos = int(info.get("positive_count", 0))
            neg = int(info.get("negative_count", 0))
            neu = int(info.get("neutral_count", 0))
            nss = float(info["net_sentiment_score"]) if info.get("net_sentiment_score") is not None else round(((pos - neg) / tot) * 100.0, 1)
            aspects_summary[asp] = {
                "positive": pos,
                "negative": neg,
                "neutral": neu,
                "mentions": tot,
                "nss": nss,
            }
            quotes_list = []
            for eq in info.get("evidence_quotes", [])[:6]:
                quotes_list.append(
                    {
                        "text": str(eq.get("clause", ""))[:240],
                        "sentiment": str(eq.get("sentiment", "NEUTRAL")),
                        "score": 0.0,
                        "rating": avg_r,
                    }
                )
            aspect_quotes[asp] = quotes_list

        # Precompute 2D MiniLM embedding cluster points (up to 160 reviews per product for fast interactive scatter)
        cluster_sample = revs.sample(n=min(140, len(revs)), random_state=42)
        c_texts = [t[:300] for t in cluster_sample["review_text"].tolist()]
        vecs = embed_texts(c_texts)
        k = min(4, max(2, len(c_texts) // 25))
        if len(c_texts) >= 6:
            svd = TruncatedSVD(n_components=2, random_state=42)
            coords = svd.fit_transform(vecs)
            km = MiniBatchKMeans(n_clusters=k, random_state=42, n_init=3)
            labels = km.fit_predict(vecs)
        else:
            coords = np.zeros((len(c_texts), 2))
            labels = np.zeros(len(c_texts), dtype=int)

        # Name each cluster cleanly via c-TF-IDF over reviews in that cluster
        cluster_docs = []
        for cid in range(k):
            grp = [c_texts[j] for j in range(len(c_texts)) if labels[j] == cid]
            cluster_docs.append(" ".join(grp) if grp else "general product feedback")
        vec_ctf = TfidfVectorizer(stop_words="english", max_features=300, ngram_range=(1, 2))
        try:
            X_c = vec_ctf.fit_transform(cluster_docs)
            terms = np.array(vec_ctf.get_feature_names_out())
            cluster_names = {}
            for cid in range(k):
                top_idx = np.argsort(X_c[cid].toarray()[0])[::-1][:3]
                cluster_names[cid] = " / ".join(terms[top_idx]) if len(top_idx) else f"Topic {cid + 1}"
        except Exception:
            cluster_names = {cid: f"Topic {cid + 1}" for cid in range(k)}

        points = []
        for j, r_cl in enumerate(cluster_sample.itertuples(index=False)):
            cid = int(labels[j])
            comp = sia.polarity_scores(r_cl.review_text[:400])["compound"]
            points.append(
                {
                    "id": int(r_cl.id),
                    "x": round(float(coords[j, 0]), 4),
                    "y": round(float(coords[j, 1]), 4),
                    "cluster": cid,
                    "topic": cluster_names.get(cid, f"Topic {cid + 1}"),
                    "rating": float(r_cl.rating),
                    "compound": round(float(comp), 3),
                    "snippet": clean_html_text(r_cl.review_text)[:200],
                }
            )

        clusters_payload = {
            "topics": [
                {
                    "cluster": cid,
                    "label": cluster_names.get(cid, f"Topic {cid + 1}"),
                    "count": int(sum(1 for p in points if p["cluster"] == cid)),
                }
                for cid in range(k)
            ],
            "points": points,
        }

        product_rows.append(
            (
                pid,
                cand["title"],
                cand["category"],
                cand["brand"],
                cand["price"],
                cand["source_corpus"],
                cand["image_url"],
                int(len(revs)),
                avg_r,
                ver_cnt,
                json.dumps(hist),
                json.dumps(aspects_summary),
                json.dumps(clusters_payload),
                json.dumps(aspect_quotes),
            )
        )

    conn.executemany(
        """
        INSERT INTO products (
            product_id, title, category, brand, price, source_corpus, image_url,
            review_count, avg_rating, verified_count, rating_hist_json,
            aspects_json, clusters_json, top_quotes_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        product_rows,
    )
    conn.commit()

    total_reviews = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
    by_source = dict(conn.execute("SELECT source_corpus, COUNT(*) FROM reviews GROUP BY source_corpus").fetchall())
    total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    conn.close()

    return {
        "total_reviews": total_reviews,
        "total_catalog_products": total_products,
        "by_source": by_source,
    }


def train_and_benchmark_models(sent_dir: Path, df_fake: pd.DataFrame) -> Dict[str, Any]:
    """Train large-scale 3-class Linear sentiment + Stylometric Fake Detector and save real metrics."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)

    # 1. Train 3-class Statistical Sentiment Model on 86,932 real Amazon Electronics reviews
    t_elec = pq.read_table(
        hf_hub_download("gyoungjr/amazon-electronics-reviews", "data/train-00000-of-00001-1eb71fcc196d6ced.parquet", repo_type="dataset")
    ).to_pandas()
    t_elec["text"] = t_elec["text"].map(clean_html_text)
    t_elec = t_elec[t_elec["text"].str.len() >= 8].copy()
    # Map 0,1 -> 0 (Negative); 2 -> 1 (Neutral); 3,4 -> 2 (Positive)
    t_elec["y3"] = t_elec["labels"].map(lambda v: 0 if v <= 1 else (1 if v == 2 else 2))

    X_tr, X_te, y_tr, y_te = train_test_split(
        t_elec["text"].tolist(),
        t_elec["y3"].tolist(),
        test_size=0.20,
        random_state=42,
        stratify=t_elec["y3"].tolist(),
    )

    vec_sent = TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=35000,
        min_df=3,
        sublinear_tf=True,
        strip_accents="unicode",
    )
    X_tr_v = vec_sent.fit_transform(X_tr)
    X_te_v = vec_sent.transform(X_te)

    clf_sent = LogisticRegression(C=1.5, max_iter=200, tol=1e-3, class_weight="balanced", solver="lbfgs")
    clf_sent.fit(X_tr_v, y_tr)
    y_pred_lr = clf_sent.predict(X_te_v)

    # Benchmark VADER vs TF-IDF LogReg on FULL held-out 17,300+ test set
    sia = SentimentIntensityAnalyzer()
    y_pred_vader_full = []
    for txt in X_te:
        c = sia.polarity_scores(txt)["compound"]
        y_pred_vader_full.append(2 if c >= 0.05 else (0 if c <= -0.05 else 1))

    # Also benchmark RoBERTa ONNX vs LogReg vs VADER on a stratified 450-row slice of the held-out test split (150 per class)
    idx_slice = []
    y_te_arr = np.array(y_te)
    rng = np.random.default_rng(42)
    for cls_id in (0, 1, 2):
        cls_indices = np.where(y_te_arr == cls_id)[0]
        chosen = rng.choice(cls_indices, size=min(150, len(cls_indices)), replace=False)
        idx_slice.extend(chosen.tolist())
    X_slice = [X_te[i] for i in idx_slice]
    y_slice = [y_te[i] for i in idx_slice]
    y_slice_roberta = run_roberta_onnx_batch(sent_dir, X_slice)
    y_slice_lr = y_pred_lr[idx_slice].tolist()
    y_slice_vader = [y_pred_vader_full[i] for i in idx_slice]

    joblib.dump({"vectorizer": vec_sent, "classifier": clf_sent, "classes": ["negative", "neutral", "positive"]}, MODELS_DIR / "v2_sentiment_3class.joblib", compress=3)

    # 2. Evaluate binary SST-2 Validation (872 sentences) for VADER vs Amazon-trained LogReg vs RoBERTa ONNX
    df_sst = pq.read_table(hf_hub_download("stanfordnlp/sst2", "data/validation-00000-of-00001.parquet", repo_type="dataset")).to_pandas()
    sst_texts = df_sst["sentence"].tolist()
    sst_y = df_sst["label"].tolist()
    sst_lr_probs = clf_sent.predict_proba(vec_sent.transform(sst_texts))
    sst_lr_bin = [1 if p[2] >= p[0] else 0 for p in sst_lr_probs]
    sst_vader_bin = [1 if sia.polarity_scores(t)["compound"] >= 0.0 else 0 for t in sst_texts]
    sst_rob_raw = run_roberta_onnx_batch(sent_dir, sst_texts)
    # RoBERTa neutral/positive vs negative
    sst_rob_bin = [0 if r == 0 else 1 for r in sst_rob_raw]

    # 3. Train Hybrid Stylometry + Word+Char TF-IDF Fake Review Detector on 40,526 reviews
    df_fk = df_fake.copy()
    df_fk["text_clean"] = df_fk["text"].map(clean_html_text)
    df_fk = df_fk[df_fk["text_clean"].str.len() >= 10].copy()
    fk_X = df_fk["text_clean"].tolist()
    fk_y = df_fk["label"].astype(int).tolist()
    fk_cats = df_fk["category"].tolist()

    fk_tr_x, fk_te_x, fk_tr_y, fk_te_y, _, fk_te_cat = train_test_split(
        fk_X, fk_y, fk_cats, test_size=0.20, random_state=42, stratify=fk_y
    )
    vec_fk = TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=25000,
        min_df=3,
        sublinear_tf=True,
    )
    X_fk_tr = hstack([vec_fk.fit_transform(fk_tr_x), csr_matrix(extract_stylometry_batch(fk_tr_x))])
    X_fk_te = hstack([vec_fk.transform(fk_te_x), csr_matrix(extract_stylometry_batch(fk_te_x))])

    clf_fk = LogisticRegression(C=2.0, max_iter=500, solver="lbfgs")
    clf_fk.fit(X_fk_tr, fk_tr_y)
    fk_pred = clf_fk.predict(X_fk_te)

    # Electronics subset slice within Fake Reviews test set
    elec_mask = [i for i, c in enumerate(fk_te_cat) if "Electronics" in str(c)]
    elec_fk_acc = accuracy_score([fk_te_y[i] for i in elec_mask], [fk_pred[i] for i in elec_mask]) if elec_mask else 0.0

    joblib.dump({"vectorizer": vec_fk, "classifier": clf_fk, "stylometry_names": [
        "word_count_norm", "char_len_norm", "avg_word_len_norm", "type_token_ratio",
        "uppercase_ratio", "exclamation_density", "first_person_ratio", "digit_ratio", "bigram_repetition"
    ]}, MODELS_DIR / "v2_fake_detector.joblib", compress=3)

    metrics = {
        "amazon_3class_full_test": {
            "train_samples": len(X_tr),
            "test_samples": len(X_te),
            "dataset": "gyoungjr/amazon-electronics-reviews",
            "tfidf_logreg": {
                "accuracy": round(float(accuracy_score(y_te, y_pred_lr)), 4),
                "macro_f1": round(float(f1_score(y_te, y_pred_lr, average="macro")), 4),
                "confusion_matrix": confusion_matrix(y_te, y_pred_lr).tolist(),
                "per_class_f1": [round(float(x), 4) for x in f1_score(y_te, y_pred_lr, average=None)],
            },
            "vader_lexicon": {
                "accuracy": round(float(accuracy_score(y_te, y_pred_vader_full)), 4),
                "macro_f1": round(float(f1_score(y_te, y_pred_vader_full, average="macro")), 4),
                "confusion_matrix": confusion_matrix(y_te, y_pred_vader_full).tolist(),
                "per_class_f1": [round(float(x), 4) for x in f1_score(y_te, y_pred_vader_full, average=None)],
            },
        },
        "amazon_3class_balanced_head_to_head": {
            "sample_size": len(X_slice),
            "per_class": 150,
            "roberta_onnx": {
                "accuracy": round(float(accuracy_score(y_slice, y_slice_roberta)), 4),
                "macro_f1": round(float(f1_score(y_slice, y_slice_roberta, average="macro")), 4),
                "neutral_f1": round(float(f1_score(y_slice, y_slice_roberta, average=None)[1]), 4),
            },
            "tfidf_logreg": {
                "accuracy": round(float(accuracy_score(y_slice, y_slice_lr)), 4),
                "macro_f1": round(float(f1_score(y_slice, y_slice_lr, average="macro")), 4),
                "neutral_f1": round(float(f1_score(y_slice, y_slice_lr, average=None)[1]), 4),
            },
            "vader_lexicon": {
                "accuracy": round(float(accuracy_score(y_slice, y_slice_vader)), 4),
                "macro_f1": round(float(f1_score(y_slice, y_slice_vader, average="macro")), 4),
                "neutral_f1": round(float(f1_score(y_slice, y_slice_vader, average=None)[1]), 4),
            },
        },
        "sst2_validation": {
            "samples": len(sst_texts),
            "roberta_onnx_accuracy": round(float(accuracy_score(sst_y, sst_rob_bin)), 4),
            "tfidf_amazon_logreg_accuracy": round(float(accuracy_score(sst_y, sst_lr_bin)), 4),
            "vader_accuracy": round(float(accuracy_score(sst_y, sst_vader_bin)), 4),
        },
        "fake_reviews_40k": {
            "dataset": "theArijitDas/Fake-Reviews-Dataset",
            "train_samples": len(fk_tr_x),
            "test_samples": len(fk_te_x),
            "electronics_test_samples": len(elec_mask),
            "accuracy": round(float(accuracy_score(fk_te_y, fk_pred)), 4),
            "precision": round(float(precision_score(fk_te_y, fk_pred)), 4),
            "recall": round(float(recall_score(fk_te_y, fk_pred)), 4),
            "f1": round(float(f1_score(fk_te_y, fk_pred)), 4),
            "electronics_subset_accuracy": round(float(elec_fk_acc), 4),
            "confusion_matrix": confusion_matrix(fk_te_y, fk_pred).tolist(),
        },
    }
    return metrics


def main():
    t0 = time.perf_counter()
    print("[1/4] Caching quantized ONNX Transformer models...")
    sent_dir, emb_dir = cache_onnx_models()

    print("[2/4] Loading cached Parquet & CSV datasets...")
    df_fake = pq.read_table(hf_hub_download("theArijitDas/Fake-Reviews-Dataset", "data/train-00000-of-00001.parquet", repo_type="dataset")).to_pandas()
    df_2023 = pq.read_table(hf_hub_download("debolut/amazon-reviews-2023-sampled-electronics", "data/train-00000-of-00001.parquet", repo_type="dataset")).to_pandas()
    df_mob = pd.read_csv(hf_hub_download("rkf2778/amazon_reviews_mobile_electronics", "train.csv", repo_type="dataset"))

    print("[3/4] Building SQLite FTS5 multi-corpus database & 2D semantic clusters...")
    corpus_stats = build_sqlite_and_clusters(df_mob, df_2023, df_fake, emb_dir)
    print("  CORPUS_STATS:", json.dumps(corpus_stats))

    print("[4/4] Training & benchmarking 86k Sentiment + 40k Fake-Review + RoBERTa ONNX models...")
    model_metrics = train_and_benchmark_models(sent_dir, df_fake)

    payload = {
        "corpus_stats": corpus_stats,
        "benchmarks": model_metrics,
        "built_in_seconds": round(time.perf_counter() - t0, 1),
    }
    RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("DONE in", payload["built_in_seconds"], "s ->", RESULTS_PATH)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
