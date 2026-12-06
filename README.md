<p align="center">
  <img src="share_assets/logo-full-dark.png" alt="ReviewLens Logo" width="460" />
</p>

[![ReviewLens Test Suite](https://github.com/Vinayvardhan224/Reviewlens/actions/workflows/python-tests.yml/badge.svg)](https://github.com/Vinayvardhan224/Reviewlens/actions)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.42+-FF4B4B.svg)](https://streamlit.io)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688.svg)](https://fastapi.tiangolo.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED.svg)](https://www.docker.com/)
[![Download Android APK](https://img.shields.io/badge/Download-Android%20APK-34D399?logo=android&logoColor=white)](https://github.com/Vinayvardhan224/Reviewlens/releases/latest/download/ReviewLens.apk)

**ReviewLens** is an explainable Natural Language Processing (NLP) intelligence platform and smart shopping decision-support system built with Python, Streamlit, FastAPI, VADER, spaCy, and scikit-learn. It transforms raw customer product reviews into transparent Aspect-Based Sentiment Analysis (ABSA) scorecards, flags rating-sentiment anomalies and deceptive spam patterns, clusters hidden review themes with Latent Dirichlet Allocation (LDA), compares same-category products head-to-head with evidence-gated verdicts, and ships as a live web app ([https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app](https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app)), installable PWA, and downloadable Android APK.

---

## 📸 Screenshots

| View | Preview / Status |
| :--- | :--- |
| **Login & Split Hero** | ![Desktop Login](share_assets/reviewlens_login_desktop.png) |
| **Mobile View (390px)** | ![Mobile View](share_assets/reviewlens_mobile_view.png) |
| **Home / Product Storefront** | ![Desktop Home](share_assets/reviewlens_home_desktop.png) |
| **Review Intelligence & Aspects** | ![Aspect Sentiment Snapshot](share_assets/reviewlens_analytics_dashboard.png) |
| **Live Review Analyzer** | ![Live Review Analyzer](share_assets/reviewlens_live_analyzer.png) |
| **Product Comparison** | ![Product Comparison](share_assets/reviewlens_comparison.png) |
| **Model Evaluation & Confusion Matrices** | ![VADER vs LogReg](results/cm_logistic_regression.png) |

---

## 🌟 Implemented Features

- **Review Intelligence & Catalogue Explorer**: Grouped sidebar navigation (`WORKSPACE`, `COMPARE`, `SHOP`, `RESEARCH`), keyword search, brand/price/rating filters, curated 12-product catalogue with INR formatting, and Amazon India outbound links.
- **Live Review Analyzer & Diagnostic Lab**: Real-time VADER polarity + custom e-commerce domain modifiers, word-level highlight explainability (`components/highlight.py`), Plutchik-style emotion distribution, rating-sentiment mismatch flagging, `"Try a sample"` quick review cycling (`Sample data`), non-English detection warning, managerial response drafts, SWOT synthesis, and Vector-inspired 6-layer Engineering Action Briefs with Gherkin BDD export.
- **Category-Specific ABSA & Quote Grounding**: Separate taxonomies for *Smartphones*, *Laptops*, *Headphones*, and *Cameras*, clause-level contrastive splitting (`but`, `however`, `although`), unique quote attribution (no quote duplicated across aspects), and `None` / `"Insufficient review data"` reporting when mentions are absent.
- **Evidence-Gated Product Comparison**: Supports 2 or 3 products strictly within the same category (mixed categories refused), enforces `>= 3` mentions per aspect for wins, reports `"Too close to call"` for small (`< 10` reviews), imbalanced, or near-equal samples, compares differing specifications objectively, and visualizes aspect polygons on radar charts.
- **Algorithmic Recommendations**: Weighted composite ranking ($\text{Rating} \times 0.30 + \text{NSS}_{\text{norm}} \times 0.45 + \text{CSAT} \times 0.25$) selecting *Best Overall*, *Best Budget*, and aspect winners (`>= 3` mentions required).
- **Topic Modeling & Extractive Review Q&A**: Unsupervised sklearn LDA topic clustering (`k = 2..6`) and TF-IDF cosine-similarity extractive Q&A with citation badges (zero external LLM calls).
- **Custom CSV & Excel Batch Analyzer + PDF Dossier**: Up to 5,000-row `.csv`, `.xlsx`, and `.xls` upload (with multi-sheet picker, `"What we found"` load summary, `"Use sample file"` / `"Download sample file"` buttons for `data/sample_reviews.xlsx`), non-English flagging & default batch exclusion (`Include them anyway` toggle), temporal burst detection, near-duplicate review flagging, word driver charts, and downloadable ReportLab PDF dossiers.
- **Saved Analyses Workspace**: Per-user analysis snapshots (`data/saved_analyses.json`, git-ignored, atomic lock writes, 50-item cap) accessible under `💾 Saved Analyses` to reopen, search, rename, delete (with confirmation), export PDF, and compare two saved runs side by side.
- **FastAPI Microservice & CLI**: REST API (`api.py`) with Swagger UI at `/docs`, sliding-window IP rate limiter (60 req/min), optional API-key auth (`X-API-Key` / Bearer), 15 MB payload cap, CSV upload validation, plus CLI tool (`cli.py`).
- **Hardened Authentication & Intro**: Single-render auth gate before data loading, salted PBKDF2-HMAC-SHA256 (600k iterations), email OTP hashing/cooldown/attempt limits, lockout after 5 failures, Guest access, Demo Mode isolation (`DEMO_ACCOUNTS` + signups only), and a < 6 KB pure-CSS opening intro overlay respecting `prefers-reduced-motion`.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    User([Shopper / Evaluator]) --> Intro[CSS Intro Overlay<br/>Once per session / Reduced-motion safe]
    Intro --> AuthGate{Auth Gate<br/>modules/auth.py}
    AuthGate -->|Unauthenticated| LoginView[Login & Landing Page<br/>Email+PW / OTP / OAuth / Guest]
    AuthGate -->|Authenticated| CacheLoad[@st.cache_data CSV Loaders<br/>& @st.cache_resource NLTK]

    subgraph NLP_Core [Local Python NLP Engine]
        Pre[Cleaner & Contractions<br/>Curly quote + negation scope]
        VADER[VADER Polarity + Domain Lexicon]
        ABSA[Category Taxonomy + spaCy Dependency ABSA]
        Spam[Heuristic + ExtraTrees Spam Classifier]
        LDA[LDA Topic Model + TF-IDF Q&A]
    end

    CacheLoad --> UI[Streamlit App UI — app.py]
    REST[FastAPI Service — api.py] --> NLP_Core
    CLI[CLI Pipeline — cli.py] --> NLP_Core
    UI --> NLP_Core
    UI --> PDF[ReportLab PDF Dossier & CSV Export]
```

---

## 📂 Datasets & Provenance

| Dataset File | Records | Source | Purpose in ReviewLens |
| :--- | :---: | :--- | :--- |
| `data/products.csv` | **12** products | Curated (`prepared_demo`) | Demo storefront catalogue across Smartphones, Laptops, Headphones, Cameras |
| `data/reviews.csv` | **101** reviews | Curated (`prepared_demo`) | Storefront ABSA, comparison, and recommendation demonstrations |
| `data/benchmark_sentiment.csv` | **50** samples | Hand-labelled (`labelled_benchmark`) | Fast regression sanity checks for sentiment and spam rules |
| `data/real_amazon_reviews.csv` | **997** reviews | UCSD Amazon Electronics (McAuley et al.) | Head-to-head empirical evaluation of VADER vs TF-IDF + Logistic Regression (`697` train / `150` val / `150` test) |
| `data/public_sst2_benchmark.csv` | **872** sentences | Stanford SST-2 / GLUE Dev Set | Independent public polarity cross-validation |
| `data/semeval_laptop_benchmark.csv` | **654** annotations (100 sents) | SemEval-2014 Task 4 (Laptops) | Aspect extraction precision, recall, and F1 benchmarking |
| `data/deceptive_opinion.csv` | **1,600** reviews | Ott et al. (ACL 2011) | Supervised ExtraTrees deceptive review detection (`1,120` train / `240` val / `240` test) |
| `data/sample_*.csv` | **61** reviews (6 files) | Curated demo subsets | Sample CSV files for testing batch upload |

---

## 📊 Evaluation Results

All tables below are generated automatically from `results/*.json` and benchmark modules by running `python scripts/update_readme_results.py`:

<!-- RESULTS_START -->
#### 1. Real E-Commerce Sentiment Benchmark (`results/model_comparison.json` — UCSD Amazon Electronics Review Corpus, $N=997$: 697 train / 150 val / 150 test)

| Metric | VADER Lexicon | TF-IDF + Logistic Regression | Delta |
| :--- | :---: | :---: | :---: |
| **Test Accuracy** | **75.33%** | **73.33%** | `-2.00%` |
| **Macro F1** | **0.4323** | **0.4578** | `+0.0255` |
| **Macro Precision** | 41.20% | 46.11% | `+4.91%` |
| **Macro Recall** | 45.73% | 45.65% | `-0.08%` |
| **Negative F1** | 0.4167 | 0.4390 | `+0.0223` |
| **Neutral F1** | 0.0000 | 0.0833 | `+0.0833` |
| **Positive F1** | 0.8803 | 0.8511 | `-0.0292` |

#### 2. Deceptive Opinion Spam Classifier (`results/fake_review_metrics.json` — Ott et al. Deceptive Opinion Spam Benchmark (ACL 2011), $N=1600$: 1120 train / 240 val / 240 test)

| Model Architecture | Test Accuracy | Precision | Recall | F1-Score |
| :--- | :---: | :---: | :---: | :---: |
| Supervised Tree Ensemble (ExtraTrees n=200) + TF-IDF (1-3 ngrams) | **90.42%** | **88.19%** | **93.33%** | **90.69%** |

> *Trained on Ott et al. (ACL 2011) deceptive hotel reviews; accuracy on Amazon electronics reviews may vary due to domain shift.*

#### 3. Public Polarity Cross-Validation (Stanford Sentiment Treebank (SST-2 / GLUE Dev Set), $N=872$)

| Model | Accuracy | Macro F1 | Provenance |
| :--- | :---: | :---: | :--- |
| VADER Lexicon (3-class exact / binary polarized) | 55.62% / 67.55% | 0.593 | Locally computed |
| TF-IDF (1-2 n-grams, 10k features) + Logistic Regression (C=2.0) | 81.31% | 0.812 | Locally computed |
| distilbert-base-uncased-finetuned-sst-2-english | 91.3% | 0.912 | Published reference value (HuggingFace/GLUE) |

#### 4. Gold Aspect Extraction (SemEval-2014 Task 4 (Laptops ABSA Gold Benchmark), $N=100$ sentences)

| Method | Precision | Recall | F1-Score |
| :--- | :---: | :---: | :---: |
| spaCy Noun Chunks + Dependency Parsing (en_core_web_sm) | **54.5%** | **84.1%** | **66.1%** |
<!-- RESULTS_END -->

**Honest Interpretation (One Sentence Per Metric):**
- **Test Accuracy (`75.33%` VADER / `73.33%` LogReg)**: Measures total exact predictions on the held-out Amazon test split, which is skewed toward the majority positive class (`115/150` reviews).
- **Macro F1 (`0.4323` VADER / `0.4578` LogReg)**: Weights Negative, Neutral, and Positive classes equally so rare negative and mixed errors are penalized fairly rather than masked by positive majority accuracy.
- **Macro Precision & Recall (`46.11%` / `45.65%` LogReg; `41.20%` / `45.73%` VADER)**: Shows conservative class separation where class balancing improves minority precision at the cost of neutral ambiguity.
- **Neutral F1 (`0.0000` VADER / `0.0833` LogReg)**: Reflects that genuine 3-star product reviews combine positive and negative clauses, pushing net valence outside strict neutral boundaries.
- **Deceptive Spam Metrics (`90.42%` Accuracy, `88.19%` Precision, `93.33%` Recall, `90.69%` F1)**: Measured on balanced hotel reviews (Ott et al. ACL 2011), so cross-domain accuracy on electronics listings is lower due to vocabulary shift.
- **Aspect Extraction (`54.5%` Precision, `84.1%` Recall, `66.1%` F1)**: High recall captures nearly every hardware attribute on SemEval Laptops while generic product nouns lower precision.
- **Net Sentiment Score (`NSS`) & `"Not enough reviews"` Gate**: Normalizes positive minus negative share on `[-100, +100]` and blocks comparison wins or high-confidence claims whenever mentions fall below `3`.

---

## 🧪 Automated Test Suite

<!-- TEST_COUNT_START -->**281 automated unit tests** across **46 test modules**<!-- TEST_COUNT_END --> covering data validation, all 18 Streamlit views across guest & signed-in roles (`AppTest`), auth flows, OTP limits, intro overlay, NLP regressions, ABSA, comparison rules, API endpoints, PDF export, and deployment checks.

```bash
python -m unittest discover tests
ruff check --select F821,F811 .
python scripts/check_deployment.py
```

---

## 🚀 Installation & Running

### 1. Local Setup
```bash
git clone https://github.com/Vinayvardhan224/Reviewlens.git
cd Reviewlens
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python setup_nltk.py
streamlit run app.py
```
- Streamlit App: `http://localhost:8501`
- Optional FastAPI REST API (`uvicorn api:app --host 0.0.0.0 --port 8000`): Swagger docs at `http://localhost:8000/docs`.
- CLI Batch Analysis: `python cli.py analyze --text "Great battery, poor screen" --rating 4.0`.

### 2. Docker
```bash
docker compose up --build
```
Builds a Python 3.12 non-root (`appuser`) container from `requirements-lock.txt` with pre-downloaded NLTK corpora and spaCy `en_core_web_sm`. Exposes ports `8501` (Streamlit) and `8000` (FastAPI).

### 3. Streamlit Community Cloud
Live URL: **[https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app](https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app)**  
Entrypoint: `streamlit_app.py` (delegates cleanly to `app.py`). Configure Email OTP (`SMTP_HOST="smtp.gmail.com"`, `SMTP_PORT=465`, `SMTP_USER`, `SMTP_APP_PASSWORD` using a Google Account **2-Step Verification -> App password**), optional Google OAuth, optional Supabase, and `REVIEWLENS_DEMO_MODE="0"` in Streamlit Cloud **Secrets**, then click **Reboot app**. Without SMTP configured and Demo Mode off, new sign-ups are blocked cleanly and visitors use Guest or Google sign-in.

---

## 📱 PWA & Android APK Installation

- **Direct Android APK Download**: [**Download Android APK (v1.0.0)**](https://github.com/Vinayvardhan224/Reviewlens/releases/latest/download/ReviewLens.apk) (`https://github.com/Vinayvardhan224/Reviewlens/releases/latest/download/ReviewLens.apk`).
  - Open the downloaded `.apk` on Android and allow **"Install from unknown sources"** for your browser or file manager. Note that Android Play Protect may display a generic warning because the APK is sideloaded from GitHub Releases rather than Google Play.
- **Progressive Web App (PWA)**: Hosted at `https://vinayvardhan224.github.io/Reviewlens/` (`pwa/`). Open in Chrome (Android/Desktop) or Safari (iOS) -> *Add to Home screen* / *Install app*, or open **📲 Install App** inside ReviewLens for step-by-step instructions and a scannable QR code.
- **Custom Override**: Set `APK_URL` in `.streamlit/secrets.toml` to point the UI button to a custom release URL.

---

## 🔒 About & Privacy

- **Stored User Data**: Registration saves only your display name, lowercase email address, salted PBKDF2-HMAC-SHA256 password hash (600,000 iterations), and session preferences in local `data/users.json` (excluded from git).
- **No Plaintext Passwords or Leaks**: Passwords and OTP verification codes are never persisted or written to logs in plain text; `logs/auth_events.jsonl` records only SHA-256 hashed identifiers.
- **Demo Data Disclosure**: The 12 catalogue products and 101 default storefront reviews are prepared demonstration samples (`prepared_demo`).
- **No Third-Party AI Calls**: Every NLP component runs strictly locally in Python/scikit-learn/NLTK/spaCy — no review text or user query is transmitted to OpenAI or external LLM providers.

---

## ⚠️ Known Limitations

1. **Small Prepared Demo Storefront**: Default storefront contains 12 products and 101 reviews; products with `< 3` aspect mentions or `< 10` reviews automatically restrict comparison wins and lower confidence tiers.
2. **English-Only Optimization**: VADER rules, negation windows, and category taxonomies expect English text; `modules/language_check.py` warns on likely non-English reviews in Live Analyzer and excludes flagged non-English rows from batch headline metrics by default unless `"Include them anyway"` is checked.
3. **SST-2 Domain Mismatch**: Stanford SST-2 evaluates short movie-review snippets rather than multi-aspect consumer electronics reviews.
4. **DistilBERT Published Reference**: DistilBERT (`91.3%` accuracy on SST-2) is cited as a published HuggingFace/GLUE reference value rather than run locally inside lightweight free-tier containers.
5. **Weak Neutral Class on VADER**: VADER relies on explicit sentiment lexicons (`[-0.05, +0.05]` deadband), resulting in `0.0000` neutral F1 on the 150-review Amazon electronics held-out split (`results/model_comparison.json`).
6. **Moderate Syntactic Aspect Precision**: SemEval-2014 Task 4 Laptop evaluation achieves `84.1%` recall but `54.5%` precision because noun-chunk dependency parsing captures general nouns alongside concrete product features.
7. **Fake-Review Domain Shift**: The ExtraTrees spam classifier (`90.42%` test accuracy on Ott et al.) was trained on Chicago hotel reviews, so electronics spam relies additionally on heuristic checks.
8. **Temporary Storage Without Supabase**: Accounts (`data/users.json`) and saved analyses (`data/saved_analyses.json`) persist across Streamlit Cloud restarts only when `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` are configured (see [DEPLOY.md](DEPLOY.md)); otherwise free hosting resets container disk files on restart.
9. **APK Requires Internet**: The Android APK is a Capacitor web wrapper pointing to the live Streamlit Cloud app and requires active internet connectivity.
10. **Google Sign-In Restriction in APK**: Google OAuth blocks embedded Android WebViews (`disallowed_useragent`); use Email/Password, Email OTP, or Guest login inside the APK, or use the PWA/browser for Google Sign-In.

---

## 🛠️ Troubleshooting

- **App says sleeping or takes ~30 s to load**: Free-tier Streamlit Community Cloud containers hibernate after inactivity; wait ~20–30 seconds and click Retry in the PWA if prompted.
- **Google Sign-In fails inside the installed APK**: Expected WebView restriction (`disallowed_useragent`). Sign in with Email/Password or Guest mode inside the APK, or use Chrome/PWA.
- **Android blocks APK installation**: Enable *"Install unknown apps / Install from unknown sources"* for Chrome or your File Manager when opening `ReviewLens.apk`.
- **OTP email not arriving or sign-up disabled**: Create a 16-character **App password** in your Google Account (**Security -> 2-Step Verification -> App passwords**) and set `SMTP_HOST="smtp.gmail.com"`, `SMTP_PORT=465`, `SMTP_USER`, and `SMTP_APP_PASSWORD` in Streamlit Secrets when `REVIEWLENS_DEMO_MODE="0"`. Also check Spam/Junk folders.
- **Account disappeared after cloud restart**: Streamlit Cloud uses ephemeral container disk; register again or use Demo Mode credentials (`demo@reviewlens.com`) when Demo Mode is active, or explore immediately via Guest access.

---

## 📚 Documentation Index

Full academic report, live demo script, 40-question viva guide, slide outline, UI guide, quality benchmarks, and known issues are indexed in **[docs/README.md](docs/README.md)**.

---

## 🔗 Share

Share **[ReviewLens](https://vinayvardhan224.github.io/Reviewlens/)** (`https://vinayvardhan224.github.io/Reviewlens/`): Hover or tap ReviewLens to open.

## 📜 License

MIT License — ReviewLens Team / Vinay Vardhan.
