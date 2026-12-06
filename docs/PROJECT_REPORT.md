# ReviewLens: An Explainable NLP Intelligence & Deceptive Opinion Detection Platform for E-Commerce

**Final Academic Project Report Draft**

---

## Abstract

Online product reviews strongly influence consumer purchasing behavior, yet prospective buyers face high cognitive load when reading hundreds of unstructured comments alongside rating contradictions and synthetic promotional text. This report presents **ReviewLens**, an explainable Natural Language Processing (NLP) intelligence platform and smart shopping decision-support system built with Python, Streamlit, FastAPI, NLTK (VADER), spaCy, and scikit-learn. ReviewLens integrates rule-based and supervised sentiment scoring, category-specific Aspect-Based Sentiment Analysis (ABSA) with contrastive clause splitting, Latent Dirichlet Allocation (LDA) topic discovery, TF-IDF extractive question answering, and multi-signal deceptive review detection combining heuristics with a supervised ExtraTrees classifier. Empirical evaluations across curated demonstration reviews ($N=101$), UCSD Amazon Electronics ($N=997$), Stanford SST-2 ($N=872$), SemEval-2014 Task 4 Laptops ($N=100$ sentences / $654$ annotations), and Ott et al. Deceptive Opinion Spam ($N=1,600$) demonstrate fast local execution alongside transparent documentation of precision trade-offs and domain-shift boundaries. The system is packaged with hardened PBKDF2-HMAC-SHA256 authentication, a FastAPI microservice, a Docker configuration, a Progressive Web Application (PWA), and a Capacitor Android APK wrapper.

---

## 1. Introduction & Problem Formulation

### 1.1 Problem Statement
Modern e-commerce marketplaces condense hundreds of customer opinions into a single arithmetic mean star rating. This single aggregate metric hides conflicting product trade-offs (for instance, a smartphone praised for its 120Hz AMOLED display while criticized for rapid battery drain or thermal throttling), disguises rating-sentiment anomalies where star scores contradict written feedback, and offers minimal protection against deceptive or repetitive review templates.

### 1.2 Objectives
The primary objectives of ReviewLens are:
1. Build a transparent, local-first NLP pipeline that computes review polarity, Net Sentiment Score (NSS), Customer Satisfaction (CSAT), emotions, and token-level attributions without transmitting user reviews to external third-party AI APIs.
2. Deconstruct reviews by product category (*Smartphones, Laptops, Headphones, Cameras*) using clause-level contrastive splitting (`but`, `however`, `although`, `whereas`) so positive and negative aspects in the same sentence are scored independently.
3. Enforce statistical honesty in side-by-side product comparisons and recommendations via minimum evidence gates (`>= 3` mentions per aspect win, `"Too close to call"` for `< 10` reviews or narrow deltas).
4. Evaluate sentiment, aspect extraction, and spam detection against genuine public academic corpora while documenting real error cases and domain-shift limitations candidly.
5. Deliver a secure multi-interface application (Streamlit web UI, FastAPI REST API, CLI utility, PWA, and Android APK).

---

## 2. Related Work

- **Lexicon & Rule-Based Sentiment Analysis**: Rule-based valence dictionaries such as VADER encode lexical polarity alongside capitalization, exclamation intensity, and negation cues, offering deterministic explainability and sub-millisecond inference on CPU `[add citation]`.
- **Supervised & Transformer Baselines**: Sparse bag-of-n-grams representations (TF-IDF) paired with regularized linear models (Logistic Regression) serve as interpretable classical baselines against neural transformers such as DistilBERT on sentence benchmarks like SST-2 / GLUE `[add citation]`.
- **Aspect-Based Sentiment Analysis (ABSA)**: Fine-grained opinion mining links sentiment polarity to explicit product attributes rather than whole-document averages, commonly benchmarked via SemEval-2014 Task 4 `[add citation]`.
- **Deceptive Opinion Spam Detection**: Supervised n-gram and ensemble models trained on gold deceptive corpora such as Ott et al. identify linguistic patterns distinguishing truthful experiences from fabricated reviews `[add citation]`.
- **Unsupervised Topic Modeling & Retrieval**: Generative probabilistic topic models such as Latent Dirichlet Allocation (LDA) and TF-IDF cosine retrieval surface recurring themes and grounded evidence snippets without labelled topic supervision `[add citation]`.

---

## 3. System Architecture & Module Descriptions

ReviewLens separates reusable NLP core logic (`reviewlens/`) from Streamlit application workflows (`app.py`, `modules/`, `components/`) and REST/CLI interfaces (`api.py`, `cli.py`).

```mermaid
flowchart TD
    User([Shopper / Examiner]) --> Intro[CSS Opening Intro Overlay<br/>components/intro.py]
    Intro --> Auth{Auth Gate<br/>modules/auth.py}
    Auth -->|Logged Out| LoginUI[Login / Signup / Guest / Demo]
    Auth -->|Authenticated| Load[Cached CSV & NLTK Loaders<br/>@st.cache_data / @st.cache_resource]
    Load --> UI[Streamlit Multiview Router — app.py]
    REST[FastAPI REST Service — api.py] --> Core[reviewlens Core NLP Pipeline]
    CLI[Terminal CLI — cli.py] --> Core
    UI --> Core
    UI --> Mods[Application Modules — modules/]
```

`[Figure: Architecture & Desktop Login Experience - insert share_assets/reviewlens_login_desktop.png]`

### 3.1 Core Modules (`reviewlens/` & `modules/`)
- **Preprocessing (`reviewlens/preprocessing/cleaner.py`, `modules/preprocessing.py`)**: Strips HTML/URLs, maps common sentiment emojis to neutral single-word tokens, normalizes curly apostrophes (`’`, `‘`) before expanding contractions (`won't -> will not`), splits reviews into sentences and contrastive clauses, and tracks 3-token negation scope windows.
- **Sentiment Engine (`reviewlens/sentiment/vader_analyzer.py`, `modules/sentiment.py`, `reviewlens/sentiment/emotion_analyzer.py`)**: Augments NLTK VADER with domain-adapted consumer hardware terms (`DOMAIN_SENTIMENT_LEXICON`, e.g., `"no lag": 2.6`, `"bricked"`, `"overheating"`), maps compound polarity to 1–5 star estimates, calculates Net Sentiment Score (NSS) and CSAT, flags rating-sentiment anomalies, and classifies Plutchik-inspired consumer emotions.
- **Aspect Extraction (`modules/aspect_analysis.py`, `reviewlens/absa/`)**: Supports both category-tailored taxonomies (*Smartphones, Laptops, Headphones, Cameras*) and spaCy syntactic dependency parsing (`en_core_web_sm`). Includes a guard preventing non-connectivity terms such as `"price drops"` from matching `"Connectivity"` and enforces unique quote attribution so no sentence is duplicated across multiple aspects.
- **Deceptive & Spam Detection (`reviewlens/spam_detector/detector.py`)**: Combines heuristic signals (all-caps ratio, promotional phrases, URL spam, duplicate signatures, rating contradictions) with a 9.6 MB supervised ExtraTrees classifier (`data/fake_review_model.joblib`). Rating-sentiment mismatch alone sets `has_mismatch=True` without automatically branding a review as `is_spam=True`.
- **Topic Modeling & Extractive Q&A (`modules/topic_modeling.py`, `reviewlens/topics/`, `modules/review_qa.py`)**: Runs scikit-learn LDA (`k = 2..6`) with structured insufficient-text status handling (`< 4` reviews) and executes TF-IDF cosine-similarity retrieval for natural-language review Q&A with exact review ID citations.
- **Comparison & Recommendations (`modules/comparison.py`, `components/comparison_view.py`, `modules/recommendation.py`)**: Enforces same-category comparison across 2 or 3 products, applies `"Too close to call"` and `< 3` mention guards, computes differing specifications, and produces category awards plus executive PDF dossiers (`modules/pdf_report.py`) and Jira-ready Engineering Action Briefs (`modules/action_brief.py`).
- **Auth, Intro & Mobile (`modules/auth.py`, `modules/storage.py`, `modules/otp_manager.py`, `modules/otp_email.py`, `modules/audit_logger.py`, `components/intro.py`, `components/install_page.py`)**: Single-render login gate executed prior to data loading, mandatory email OTP verification for new sign-ups (or Demo Mode sandbox sign-ups only), optional Supabase REST storage with automatic `JsonStore` fallback, pure-CSS once-per-session opening intro overlay (`< 6 KB`, `prefers-reduced-motion` aware), install hub with QR code, PWA shell (`pwa/`), and Capacitor Android wrapper (`android/`).

`[Figure: Aspect Sentiment & Product Analysis View - insert share_assets/reviewlens_analytics_dashboard.png]`

---

## 4. Datasets & Provenance

| Dataset | Size | Source & Provenance | Role in System |
| :--- | :---: | :--- | :--- |
| `data/products.csv` | **12** products | Curated (`prepared_demo`) | Storefront items across Smartphones, Laptops, Headphones, Cameras |
| `data/reviews.csv` | **101** reviews | Curated (`prepared_demo`) | Storefront ABSA, topic discovery, comparison, recommendations |
| `data/benchmark_sentiment.csv` | **50** samples | Hand-labelled (`labelled_benchmark`) | Rapid unit sanity check for polarity and spam rules |
| `data/real_amazon_reviews.csv` | **997** reviews | UCSD Amazon Electronics (McAuley et al.) | Empirical sentiment comparison (`697` train / `150` val / `150` test) |
| `data/public_sst2_benchmark.csv` | **872** sentences | Stanford SST-2 / GLUE Dev Set | Public binary polarity benchmark cross-validation |
| `data/semeval_laptop_benchmark.csv` | **654** gold rows (**100** sentences) | SemEval-2014 Task 4 (Laptops) | Dependency-based aspect extraction evaluation |
| `data/deceptive_opinion.csv` | **1,600** reviews | Ott et al. (ACL 2011) | Supervised fake-review classifier (`1,120` train / `240` val / `240` test) |

---

## 5. Methodology & Mathematical Formulations

1. **Net Sentiment Score (NSS)** (`modules/sentiment.py`):
   $$\text{NSS} = \text{round}\left(\frac{\text{pos\_count} - \text{neg\_count}}{\text{total\_count}} \times 100,\; 1\right) \in [-100, +100]$$
   Aspects with zero mentions retain `net_sentiment_score = None` (`"Insufficient review data"`) instead of an artificial `0.0`.
2. **Estimated CSAT %**:
   $$\text{CSAT} = \frac{\text{pos\_count}}{\text{total\_count}} \times 100$$
3. **Weighted Composite Decision Score** (`modules/recommendation.py`, `modules/comparison.py`):
   $$\text{Score} = \left(0.30 \times \frac{\text{Rating}}{5.0} \times 100\right) + \left(0.45 \times \frac{\text{NSS} + 100}{2}\right) + (0.25 \times \text{CSAT})$$
4. **Comparison Verdict & Confidence Logic** (`modules/comparison.py`):
   - *Confidence Tier*: **Low** if `min_reviews < 10` or `total_sample < 30`; **Medium** if `min_reviews < 30` or `total_sample < 75`; **High** otherwise.
   - *Verdict Selection*:
     - If `min_reviews < 10`: returns **"Too close to call"** (insufficient sample size).
     - Else if `min_reviews < 30` and `max_reviews / min_reviews >= 4.0`: returns **"Too close to call"** (severe sample imbalance).
     - Else if composite `score_diff <= 5.0`: selects the lower-priced option ONLY if price is `>= 15%` cheaper; otherwise returns **"Too close to call"**.
     - Else (`score_diff > 5.0`): declares **"Best pick: `<product>`"** alongside a transparent **"The catch"** disclosure naming what the runner-up leads in or its price advantage.
   - *Aspect Win Gate*: Requires `>= 3` mentions per compared product and `top_delta >= 2.0` NSS points (`"Tie"` if `< 2.0`, `"Not enough reviews"` if `< 3` mentions).

---

## 6. Empirical Evaluation & Results

### 6.1 Real Amazon Electronics Split (`results/model_comparison.json`)
Evaluated on `N=997` UCSD Amazon Electronics reviews (`697` train, `150` validation, `150` held-out test, seed `42`; tuned TF-IDF `(1,2)`-grams, `C=0.1`, `class_weight="balanced"`):

| Metric | VADER Lexicon Engine | TF-IDF + Logistic Regression | Delta |
| :--- | :---: | :---: | :---: |
| **Test Accuracy** | **75.33%** | **73.33%** | `-2.00%` |
| **Macro F1-Score** | **0.4323** | **0.4578** | `+0.0255` |
| **Macro Precision** | 41.20% | 46.11% | `+4.91%` |
| **Macro Recall** | 45.73% | 45.65% | `-0.08%` |
| **Negative F1** | 0.4167 | 0.4390 | `+0.0224` |
| **Neutral F1** | 0.0000 | 0.0833 | `+0.0833` |
| **Positive F1** | 0.8803 | 0.8511 | `-0.0293` |

`[Figure: Sentiment Confusion Matrix (Logistic Regression) - insert results/cm_logistic_regression.png]`  
`[Figure: Sentiment Confusion Matrix (VADER) - insert results/cm_vader.png]`

### 6.2 Deceptive Opinion Spam Classifier (`results/fake_review_metrics.json`)
Trained and evaluated on Ott et al. (`N=1,600`: `1,120` train, `240` validation, `240` held-out test) using ExtraTrees (`n=200`) + TF-IDF (1–3 n-grams, 5,000 max features):

| Metric | Held-Out Test Value |
| :--- | :---: |
| **Accuracy** | **90.42%** |
| **Precision** | **88.19%** |
| **Recall** | **93.33%** |
| **F1-Score** | **90.69%** (`0.9069`) |
| **Confusion Matrix** | `[[105 TN, 15 FP], [8 FN, 112 TP]]` |

### 6.3 Public Cross-Validation Benchmarks (`modules/evaluation.py`)
- **Stanford SST-2 Dev Set (`N=872`)**:
  - VADER Lexicon: **55.62%** 3-class accuracy (**67.55%** binary excluding `154` neutral predictions), `0.593` macro F1.
  - TF-IDF (1–2 n-grams, 10k features) + Logistic Regression (`C=2.0`, trained on 67,349 SST-2 train sentences): **81.31%** accuracy, **0.812** macro F1.
  - DistilBERT (`distilbert-base-uncased-finetuned-sst-2-english`): **91.3%** accuracy, **0.912** macro F1 *(Published HuggingFace/GLUE reference value; not run locally)*.
- **SemEval-2014 Task 4 Laptops (`N=100` sentences)**:
  - spaCy Noun Chunks + Dependency Parsing (`en_core_web_sm`): **54.5%** precision, **84.1%** recall, **66.1%** F1-score.
- **Curated Demo Corpus (`data/reviews.csv`, `N=101`)**:
  - Rating polarity agreement: **69.31%**.

---

## 7. Qualitative Error Analysis (10 Real Misclassified Examples)

The following 10 concrete failure cases are extracted directly from `results/error_analysis.csv`:

| # | Model | True Rating | True Label | Predicted Label | Root Cause | Excerpt (`results/error_analysis.csv`) | One-Line Explanation |
| :---: | :--- | :---: | :---: | :---: | :--- | :--- | :--- |
| 1 | TF-IDF + LogReg | 3.0 | neutral | positive | `boundary_neutral` | *"For the price, you can't beat it. Mine didn't come with any screws for the TV... does not tilt up and down..."* | Strong positive idiom ("can't beat it") outweighs missing-hardware complaints in linear weights. |
| 2 | TF-IDF + LogReg | 1.0 | negative | positive | `lexical_ambiguity` | *"...Worked great for a couple of months after that. Then since yesterday, it just stopped reading... horrible waste..."* | Past-tense praise tokens ("worked great") dilute the late failure event into a positive prediction. |
| 3 | TF-IDF + LogReg | 4.0 | positive | negative | `negation` | *"I bought the Nook last week... Touch screen is sluggish... Little bit heavy, certainly heavier than medium size hard cover book."* | Detailed listing of minor ergonomic drawbacks produces more negative n-grams than 4-star intent. |
| 4 | TF-IDF + LogReg | 2.0 | negative | positive | `negation` | *"...few hours after using it, the fuse blew up and the device didn't work after that. Very disapppointed."* | Misspelled "disapppointed" falls out-of-vocabulary while neutral setup words anchor positive class prior. |
| 5 | TF-IDF + LogReg | 2.0 | negative | positive | `negation` | *"...responded by doing Nothing... The little monster came back just as dumb as before. It does show cute screens..."* | Literal positive adjective ("cute") overrides sarcastic frustration and "Nothing" negation cues. |
| 6 | TF-IDF + LogReg | 2.0 | negative | positive | `negation` | *"Not as good as the built in mic of my Nexus 4... It was cheap, so I'm not too broken hearted about it..."* | Weak linear handling of multi-word negated praise ("Not as good as") and "broken hearted". |
| 7 | TF-IDF + LogReg | 3.0 | neutral | positive | `boundary_neutral` | *"It's okay and easy to use but feels a bit flimsy although I don't use it often, so I'm glad I have it."* | Mixed balanced 3-star feedback shifts positive due to sparse 3-star neutral training separation. |
| 8 | VADER Lexicon | 5.0 | positive | negative | `negation` | *"This HDMI cable got shipped the same day... I was thinking it would work from my Canon SLR... but it doesn't. I have a small lcd screen I use, and it works perfect..."* | Negation phrase "it doesn't" carries stronger negative valence than the concluding "works perfect". |
| 9 | VADER Lexicon | 2.0 | negative | neutral | `boundary_neutral` | *"I bought this device so I can use my laptop and charge my phone... fuse blew up and didn't work after that. Very disapppointed."* | Technical setup context combined with misspelled target word keeps compound inside $[-0.05, +0.05]$. |
| 10 | VADER Lexicon | 5.0 | positive | neutral | `boundary_neutral` | *"Exactly as described.Very heavy duty.Lots of parts to make any installation work.Excellent value."* | Missing whitespace after periods prevents proper sentence tokenization (`as described.Very...`). |

---

## 8. Security & Privacy Architecture

1. **Password Storage (`modules/auth.py`)**: Salted **PBKDF2-HMAC-SHA256** with **600,000 iterations** and 16-byte random salt (`secrets.token_hex(16)`), enforcing complexity checks and transparent legacy hash upgrade upon valid login.
2. **Cryptographic OTP Manager (`modules/otp_manager.py`, `modules/otp_email.py`)**: 6-digit codes via `secrets.randbelow`, stored only as salted SHA-256 hashes (verified with `hmac.compare_digest`), **5-minute expiration**, **3 verification attempts max**, **60-second resend cooldown**, **5 sends/hour/recipient**, and **100 sends/24h global cap**.
3. **Brute-Force Lockout**: 5 consecutive invalid login attempts trigger a disk-backed **10-minute lockout** (`data/auth_lockouts.json`).
4. **Demo Mode Guardrails**: Mock bypass (`123456`) activates only when `REVIEWLENS_DEMO_MODE=1` AND strictly for `DEMO_ACCOUNTS` or brand-new signups — never for resetting real existing user passwords.
5. **Atomic Storage & Audit Logs**: `users.json` uses temp-file + `os.fsync()` + `os.replace()` under `threading.Lock()`. `modules/audit_logger.py` writes only 16-char SHA-256 hashed identifiers to `logs/auth_events.jsonl`.
6. **API Hardening (`api.py`)**: Sliding-window `60 req/min` IP rate limiter with stale-key pruning, `15 MB` body cap, `100` batch limit, and constant-time API key verification (`secrets.compare_digest`).

---

## 9. Deployment & Mobile Packaging

- **Streamlit Community Cloud**: Deployed at `https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app` via `streamlit_app.py`.
- **Docker**: Multi-port container (`8501`, `8000`) built on `python:3.12-slim` with pinned `requirements-lock.txt`, pre-cached NLTK/spaCy models, and non-root `appuser` (`uid=1000`).
- **Progressive Web App (PWA)**: Hosted in `pwa/` with service worker offline fallback (`pwa/offline.html`) and synchronized splash screen (`#0E0B1F`).
- **Android APK Wrapper**: Capacitor project (`android/`) and release link (`ReviewLens.apk` via GitHub Releases), paired with a 3-second pure-CSS opening logo animation (`components/intro.py`).

`[Figure: Responsive Mobile Login Screen - insert share_assets/reviewlens_mobile_view.png]`

---

## 10. Limitations & Future Work

### 10.1 Key Limitations
- Prepared storefront sample (`12` products, `101` reviews) and English-only lexical pipelines.
- Neutral classification remains weak for rule-based VADER (`0.0000` neutral F1 on UCSD Amazon held-out test set).
- SemEval-2014 aspect extraction reaches `84.1%` recall with `54.5%` precision due to unpruned noun chunks.
- Hotel-trained fake-review classifier (`90.42%` test accuracy) exhibits cross-domain shift when transferred to technical hardware reviews.
- Accounts and saved analyses persist across Streamlit Cloud restarts only when optional Supabase storage (`SUPABASE_URL`, `SUPABASE_SERVICE_KEY`) is configured; otherwise local JSON container files reset on restart.
- Free Streamlit Community Cloud containers sleep after inactivity (first wake-up may take ~30 s; the PWA splash screen auto-retries for up to 90 s).
- Android APK requires active internet connectivity; inside the installed app or embedded frame use email or Guest, while Google sign-in works in the browser version.

### 10.2 Future Work
1. **Production VPS Scaling**: Deploy on a persistent container host backed by managed PostgreSQL/Supabase alongside background workers for automated ingestion.
2. **Engine Unification**: Consolidate `modules/` helpers and `reviewlens/` core pipeline adapters into a single unified service layer.
3. **Multilingual & Hinglish Support**: Integrate code-mixed tokenizers and multilingual transformer embeddings for regional Indian e-commerce feedback.
4. **Fine-Tuned Emotion & Sarcasm Detection**: Train lightweight distilled models specifically calibrated for subtle hardware sarcasm and 3-star neutral separation.

---

## 11. Conclusion

ReviewLens delivers a complete, mathematically auditable consumer intelligence system bridging classical explainable NLP, statistical evidence gating, multi-layer authentication security, and cross-platform delivery. Empirical testing across 284 unit checks across 46 modules, five evaluation corpora, and real failure-mode analysis confirms transparency and reliability within clearly stated academic bounds.

---

## References
1. Hutto, C.J., & Gilbert, E. *VADER Sentiment Analysis* `[add citation]`.
2. Socher, R. et al. *Stanford Sentiment Treebank (SST-2 / GLUE)* `[add citation]`.
3. Pontiki, M. et al. *SemEval-2014 Task 4: Aspect Based Sentiment Analysis* `[add citation]`.
4. Ott, M. et al. *Finding Deceptive Opinion Spam by Any Stretch of the Imagination (ACL 2011)* `[add citation]`.
5. McAuley, J. et al. *UCSD Amazon Electronics Review Corpus* `[add citation]`.
6. Sanh, V. et al. *DistilBERT Reference Model Card* `[add citation]`.
7. OWASP *Password Storage Cheat Sheet (PBKDF2-HMAC-SHA256)* `[add citation]`.
