"""Rebuild the `products` catalog table in data/reviewlens_v2.db using curated top brands across clean categories.

Removes generic/unused items (old dock adapters, screen protectors, car antennas, carpet cleaners,
generic cable packs) and elevates recognized consumer electronics brands already backed by real
reviews in data/reviewlens_v2.db.
"""

from __future__ import annotations

import html
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import onnxruntime as ort
import pandas as pd
from nltk.sentiment import SentimentIntensityAnalyzer
from sklearn.cluster import MiniBatchKMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.aspect_analysis import analyze_reviews_aspects

DB_PATH = ROOT / "data" / "reviewlens_v2.db"
MINILM_DIR = ROOT / "models" / "onnx" / "minilm_embed"

CURATED_PRODUCTS: List[Tuple[str, str, str]] = [
    # (product_id, category, clean_brand)
    # 1. Audio & Headphones
    ("B07G7VT8KQ", "Audio & Headphones", "Sony"),
    ("B0105VDCZ8", "Audio & Headphones", "Bose"),
    ("B074F3YW3R", "Audio & Headphones", "Bose"),
    ("B00E657DAA", "Audio & Headphones", "Bose"),
    ("B09WWG19YS", "Audio & Headphones", "Bose"),
    ("B08PFW1S1V", "Audio & Headphones", "Soundcore"),
    ("B0935ZDCYD", "Audio & Headphones", "Anker"),
    ("B0BDSZ2KT3", "Audio & Headphones", "Jabra"),
    ("B08V47HYBW", "Audio & Headphones", "Jabra"),
    ("B099V8GPR4", "Audio & Headphones", "JBL"),
    ("B00BM5Y440", "Audio & Headphones", "JBL"),
    ("B00H7MRHKK", "Audio & Headphones", "Beats"),
    ("B07H65KP63", "Audio & Headphones", "Amazon Echo"),
    ("B08DMXDPW5", "Audio & Headphones", "Amazon Echo"),
    ("B00QEZDY2Q", "Audio & Headphones", "Sony"),
    ("B0BTP3N2HC", "Audio & Headphones", "Belkin"),
    ("B08N6HJ3FB", "Audio & Headphones", "Philips"),
    ("B0BW4PFM58", "Audio & Headphones", "OontZ"),
    ("B07S764D9V", "Audio & Headphones", "Panasonic"),
    ("B08Q2D3XR1", "Audio & Headphones", "Panasonic"),
    # 2. Tablets, E-Readers & TV
    ("B07J2FGZSM", "Tablets, E-Readers & TV", "Kindle"),
    ("B08YFJYD5Z", "Tablets, E-Readers & TV", "Amazon Fire"),
    ("B07PHQ93TV", "Tablets, E-Readers & TV", "Amazon Fire"),
    ("B07TMJ8S5Z", "Tablets, E-Readers & TV", "Amazon Fire"),
    ("B0BK6PF1RH", "Tablets, E-Readers & TV", "Roku"),
    ("B0C3NMZ2C7", "Tablets, E-Readers & TV", "Fire TV"),
    ("B075X8471B", "Tablets, E-Readers & TV", "Fire TV"),
    ("B01MY48T0O", "Tablets, E-Readers & TV", "TCL Roku"),
    ("B07S6X6RLG", "Tablets, E-Readers & TV", "Sony"),
    # 3. Smart Home & Cameras
    ("B07G5ZG3Q4", "Smart Home & Cameras", "Ring"),
    ("B0864SF4GC", "Smart Home & Cameras", "Ring"),
    ("B07K53QZTC", "Smart Home & Cameras", "Ring"),
    ("B08F6GPRH6", "Smart Home & Cameras", "Blink"),
    ("B0BWD4WGJB", "Smart Home & Cameras", "Blink"),
    ("B0BM2YG2K7", "Smart Home & Cameras", "Blink"),
    ("B07324B77V", "Smart Home & Cameras", "Blink"),
    ("B08XVF418R", "Smart Home & Cameras", "Amazon Echo"),
    ("B08M8Y6473", "Smart Home & Cameras", "Fitbit"),
    ("B0BVY5RHRR", "Smart Home & Cameras", "Apple"),
    ("B0093162RM", "Smart Home & Cameras", "Philips"),
    # 4. Storage & Peripherals
    ("B0BRQ9ZZ3D", "Storage & Peripherals", "Samsung"),
    ("B08KG14KCT", "Storage & Peripherals", "Samsung"),
    ("B06XX29S9Q", "Storage & Peripherals", "Samsung"),
    ("B0BWMY8JZP", "Storage & Peripherals", "Seagate"),
    ("B0B6D4W3R7", "Storage & Peripherals", "Seagate"),
    ("B089PMMT1X", "Storage & Peripherals", "Western Digital"),
    ("B08CKZ36N7", "Storage & Peripherals", "Kingston"),
    ("B006JH8T3S", "Storage & Peripherals", "Logitech"),
    ("B0BVBDXFHM", "Storage & Peripherals", "Logitech"),
    ("B003NR57BY", "Storage & Peripherals", "Logitech"),
    ("B09V1FT19S", "Storage & Peripherals", "SanDisk"),
    ("B0BSF17PM2", "Storage & Peripherals", "PNY"),
    ("B094NDM6ZH", "Storage & Peripherals", "Sabrent"),
    ("B0C2P7CNWG", "Storage & Peripherals", "Anker"),
    ("B00F0DD0I6", "Storage & Peripherals", "NETGEAR"),
    ("B09XK17BN5", "Storage & Peripherals", "NETGEAR"),
    ("B0BZJZKYST", "Storage & Peripherals", "TP-Link"),
    # 5. Charging & Cables
    ("B00E5PI594", "Charging & Cables", "Apple"),
    ("B00XHU3354", "Charging & Cables", "Apple"),
    ("B0C1FRBK4K", "Charging & Cables", "Anker"),
    ("B0BB6R89VF", "Charging & Cables", "Belkin"),
    ("B0BGS23YKX", "Charging & Cables", "JSAUX"),
    ("B0BGNG1294", "Charging & Cables", "Amazon Basics"),
    ("B00J46XO9U", "Charging & Cables", "iXCC"),
]

CUSTOM_STOPWORDS = list(ENGLISH_STOP_WORDS) + [
    "product", "item", "bought", "buy", "amazon", "use", "using", "used",
    "great", "good", "nice", "just", "like", "really", "works", "work",
    "one", "got", "get", "would", "also", "even", "much", "love", "very",
]


def clean_text_str(val: Any) -> str:
    if val is None:
        return ""
    s = html.unescape(str(val))
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def polish_product_title(raw: str) -> str:
    """Trim redundant Amazon SEO compatibility clutter while keeping exact model & key specs."""
    t = clean_text_str(raw)
    # Remove noisy compatibility tails
    for pat in (
        r"\s*[-–|]\s*NEW\s+20\d{2}\s+for\s+iOS.*$",
        r"\s*,?\s*Compatible with\s+(?:iPhone\s*[45678X]|Samsung Galaxy S[0-9]|ANDROID).*$",
        r"\s*,?\s*for iPhone\s*(?:X|7|6|5|4).*$",
        r"\s*\[(?:Old Version|Apple MFi Certified|Blue|Black|White)\]$",
    ):
        t = re.sub(pat, "", t, flags=re.IGNORECASE)
    # Clean trailing commas/slashes and limit to clean concise card title
    if len(t) > 92:
        cut = t[:92].rsplit(" ", 1)[0]
        t = cut
    return t.rstrip(" ,-/|([")


def load_cached_2023_metadata() -> Dict[str, Dict[str, Any]]:
    meta: Dict[str, Dict[str, Any]] = {}
    try:
        from huggingface_hub import hf_hub_download
        import pyarrow.parquet as pq

        path = hf_hub_download(
            "debolut/amazon-reviews-2023-sampled-electronics",
            "data/train-00000-of-00001.parquet",
            repo_type="dataset",
            local_files_only=True,
        )
        df = pq.read_table(path).to_pandas()
        grouped = (
            df.groupby("parent_asin")
            .agg(
                title=("product_title", "first"),
                price=("product_price", "median"),
                image_url=("image_url", "first"),
            )
        )
        for asin, r in grouped.iterrows():
            meta[str(asin)] = {
                "title": clean_text_str(r["title"]),
                "price": round(float(r["price"]), 2) if pd.notna(r["price"]) else None,
                "image_url": str(r["image_url"] or ""),
            }
    except Exception:
        pass
    return meta


def embed_texts(emb_sess: ort.InferenceSession, emb_tok: Tokenizer, texts: List[str]) -> np.ndarray:
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    chunks = []
    for i in range(0, len(texts), 32):
        encs = emb_tok.encode_batch(texts[i : i + 32])
        ids = np.array([e.ids for e in encs], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
        tids = np.zeros_like(ids)
        hidden = emb_sess.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": tids})[0]
        m = mask[:, :, None].astype(np.float32)
        pooled = (hidden * m).sum(axis=1) / np.maximum(m.sum(axis=1), 1.0)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        chunks.append(pooled / np.maximum(norms, 1e-9))
    return np.vstack(chunks)


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database missing at {DB_PATH}")
    if not (MINILM_DIR / "model_quantized.onnx").exists():
        raise FileNotFoundError(f"MiniLM ONNX missing at {MINILM_DIR}")

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    # Preserve existing price/image metadata if available
    existing_meta = {
        r["product_id"]: {"price": r["price"], "image_url": r["image_url"]}
        for r in conn.execute("SELECT product_id, price, image_url FROM products").fetchall()
    }
    hf_meta = load_cached_2023_metadata()

    emb_sess = ort.InferenceSession(str(MINILM_DIR / "model_quantized.onnx"), providers=["CPUExecutionProvider"])
    emb_tok = Tokenizer.from_file(str(MINILM_DIR / "tokenizer.json"))
    emb_tok.enable_truncation(max_length=96)
    emb_tok.enable_padding(pad_id=0, pad_token="[PAD]")
    sia = SentimentIntensityAnalyzer()

    rows_to_insert: List[Tuple[Any, ...]] = []

    for pid, category, brand in CURATED_PRODUCTS:
        revs = pd.read_sql_query(
            """
            SELECT id, rating, verified_purchase, review_text, product_title, source_corpus
            FROM reviews
            WHERE product_id = ?
            ORDER BY helpful_votes DESC, length(review_text) DESC
            """,
            conn,
            params=(pid,),
        )
        if revs.empty:
            print(f"Skipping missing {pid} ({brand})")
            continue

        raw_title = clean_text_str(revs["product_title"].iloc[0]) or clean_text_str(hf_meta.get(pid, {}).get("title", pid))
        title = polish_product_title(raw_title)
        source_corpus = str(revs["source_corpus"].iloc[0])

        meta_price = hf_meta.get(pid, {}).get("price") or existing_meta.get(pid, {}).get("price")
        meta_img = hf_meta.get(pid, {}).get("image_url") or existing_meta.get(pid, {}).get("image_url") or ""

        ratings = revs["rating"].fillna(4.0).astype(float).tolist()
        hist = {str(s): int(sum(1 for r in ratings if round(r) == s)) for s in range(1, 6)}
        avg_r = round(float(np.mean(ratings)), 2)
        ver_cnt = int(revs["verified_purchase"].fillna(0).sum())

        sample_for_absa = revs.head(220).copy()
        sample_for_absa["review_id"] = sample_for_absa["id"].astype(str)
        res_aspects = analyze_reviews_aspects(sample_for_absa, category="Auto")
        aspects_summary: Dict[str, Any] = {}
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
            aspect_quotes[asp] = [
                {
                    "text": str(eq.get("clause", ""))[:240],
                    "sentiment": str(eq.get("sentiment", "NEUTRAL")),
                    "score": 0.0,
                    "rating": avg_r,
                }
                for eq in info.get("evidence_quotes", [])[:6]
            ]

        cluster_sample = revs.sample(n=min(120, len(revs)), random_state=42)
        c_texts = [clean_text_str(t)[:300] for t in cluster_sample["review_text"].tolist()]
        vecs = embed_texts(emb_sess, emb_tok, c_texts)
        k = min(4, max(2, len(c_texts) // 10))
        if len(c_texts) >= 6:
            svd = TruncatedSVD(n_components=2, random_state=42)
            coords = svd.fit_transform(vecs)
            km = MiniBatchKMeans(n_clusters=k, random_state=42, n_init=3)
            labels = km.fit_predict(vecs)
        else:
            coords = np.zeros((len(c_texts), 2))
            labels = np.zeros(len(c_texts), dtype=int)

        cluster_docs = []
        for cid in range(k):
            grp = [c_texts[j] for j in range(len(c_texts)) if labels[j] == cid]
            cluster_docs.append(" ".join(grp) if grp else "general buyer experience")
        vec_ctf = TfidfVectorizer(stop_words=CUSTOM_STOPWORDS, max_features=300, ngram_range=(1, 2))
        try:
            X_c = vec_ctf.fit_transform(cluster_docs)
            terms = np.array(vec_ctf.get_feature_names_out())
            cluster_names = {}
            for cid in range(k):
                row_scores = X_c[cid].toarray()[0]
                top_idx = [idx for idx in np.argsort(row_scores)[::-1] if row_scores[idx] > 0][:3]
                cluster_names[cid] = " / ".join(terms[top_idx]).title() if top_idx else f"Theme {cid + 1}"
        except Exception:
            cluster_names = {cid: f"Theme {cid + 1}" for cid in range(k)}

        points = []
        for j, r_cl in enumerate(cluster_sample.itertuples(index=False)):
            cid = int(labels[j])
            comp = sia.polarity_scores(str(r_cl.review_text)[:400])["compound"]
            points.append(
                {
                    "id": int(r_cl.id),
                    "x": round(float(coords[j, 0]), 4),
                    "y": round(float(coords[j, 1]), 4),
                    "cluster": cid,
                    "topic": cluster_names.get(cid, f"Theme {cid + 1}"),
                    "rating": float(r_cl.rating or 4.0),
                    "compound": round(float(comp), 3),
                    "snippet": clean_text_str(r_cl.review_text)[:200],
                }
            )

        clusters_payload = {
            "topics": [
                {
                    "cluster": cid,
                    "label": cluster_names.get(cid, f"Theme {cid + 1}"),
                    "count": int(sum(1 for p in points if p["cluster"] == cid)),
                }
                for cid in range(k)
            ],
            "points": points,
        }

        rows_to_insert.append(
            (
                pid,
                title,
                category,
                brand,
                meta_price,
                source_corpus,
                meta_img,
                int(len(revs)),
                avg_r,
                ver_cnt,
                json.dumps(hist),
                json.dumps(aspects_summary),
                json.dumps(clusters_payload),
                json.dumps(aspect_quotes),
            )
        )

    conn.execute("DELETE FROM products;")
    conn.executemany(
        """
        INSERT INTO products (
            product_id, title, category, brand, price, source_corpus, image_url,
            review_count, avg_rating, verified_count, rating_hist_json,
            aspects_json, clusters_json, top_quotes_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )
    conn.commit()
    conn.close()
    print(f"Curated top-brand catalog built cleanly: {len(rows_to_insert)} products.")
    for row in rows_to_insert:
        print(f"  [{row[2]}] {row[3]} - {row[1][:55]} ({row[7]} revs, {row[8]}*, price={row[4]})")


if __name__ == "__main__":
    main()
