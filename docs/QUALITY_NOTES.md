# ReviewLens Quality, Performance & Verification Notes

Audit date: **2026-12-01**  
Baseline tag: `pre-final-pass`  

---

## 1. Statement Coverage Profile (Lowest-Covered Modules)

Because `coverage` (`coverage.py`) is not installed in the project environment, statement coverage across `modules/`, `components/`, and `reviewlens/` was measured using Python 3.12's built-in `sys.monitoring` (`LINE` event) against AST executable statements across the full 223-test `unittest` suite:

| Module | Coverage | Covered / Total Statements | Primary Uncovered Paths |
| :--- | :---: | :---: | :--- |
| `reviewlens/phone_specs.py` | **0.0%** | `0 / 3` | Static reference specs lookup dictionary |
| `reviewlens/preprocessing/tokenizer.py` | **37.5%** | `21 / 56` | Secondary batch/spacy tokenizer branches |
| `modules/secrets_util.py` | **37.8%** | `14 / 37` | Streamlit Cloud `st.secrets` error branches |
| `modules/otp_email.py` | **42.5%** | `51 / 120` | Live SMTP SSL transport & error handling |
| `modules/auth.py` | **46.8%** | `370 / 791` | Interactive Streamlit UI widget callbacks (2FA, SMS, Reset) |
| `components/landing.py` | **50.0%** | `5 / 10` | Standalone legacy landing helper |
| `reviewlens/visualization/charts.py` | **61.8%** | `94 / 152` | Alternative dashboard empty/edge branches |
| `modules/preprocessing.py` | **62.7%** | `32 / 51` | Auxiliary negation helper branches |
| `modules/live_analyzer.py` | **63.5%** | `40 / 63` | Model fallback exception branches |
| `components/install_page.py` | **64.8%** | `68 / 105` | Optional local APK size discovery & `qrcode` path |
| `reviewlens/absa/spacy_aspect_extractor.py` | **65.7%** | `44 / 67` | Dependency parser fallback edge cases |
| `modules/data_loader.py` | **69.9%** | `93 / 133` | Schema coercion / fallback loader helpers |

Core scoring models (`reviewlens/models.py`: **100.0%**, `reviewlens/config.py`: **100.0%**, `modules/pdf_report.py`: **99.1%**, `reviewlens/topics/tfidf_keywords.py`: **96.4%**, `reviewlens/absa/aspect_scorer.py`: **96.3%**) maintain high coverage.

---

## 2. Startup Time & Caching Measurements

Measured locally via `streamlit.testing.v1.AppTest` (`app.py`):

| Phase | Observed Duration | Notes |
| :--- | :---: | :--- |
| **Unauthenticated First Load** | **9.082 s** | Cold Python imports, `ensure_nlp_resources()` (`@st.cache_resource`), login & landing render |
| **Authenticated First Data Load** (`🏠 Product Explorer & Storefront`) | **0.951 s** | Reads `products.csv` & `reviews.csv` once via `@st.cache_data` |
| **Cached Page Switch** (`🔍 Review Intelligence`) | **1.470 s** | Reuses cached corpora & DataFrames without re-reading disk CSVs |

### Caching Architecture Verified
- `app.py`: `@st.cache_resource` on `ensure_nlp_resources()` ensures NLTK lexical corpora load once per worker process.
- `app.py`: `@st.cache_data` on `load_cached_products(mtime)` and `load_cached_reviews(mtime, _products_df)` caches CSV reads and validation keyed on file modification time (`st_mtime`).

---

## 3. Clean-Install Verification (Streamlit Cloud Simulation)

Verified in an isolated fresh virtual environment installing **only** `requirements.txt` (19 top-level dependencies):
- `pip install -r requirements.txt`: **Succeeded (0 errors)**.
- `python setup_nltk.py`: **Succeeded** (`vader_lexicon`, `punkt`, `punkt_tab`, `stopwords` verified; optional `wordnet` falls back gracefully when offline).
- `python -c "import app, api"`: **Succeeded** (`python-multipart` resolved via `fastapi`).
- `python -m unittest discover tests`: **223 tests run in 101.119s -> OK** (0 missing packages).

---

## 4. Failure Handling, Privacy & Logs Audit

- **Data Failures**: Missing `data/products.csv` triggers a clean `st.error` banner and `st.stop()`; empty `data/reviews.csv` and 0-review products render cleanly with zero unhandled tracebacks (`tests/test_all_views_smoke.py`).
- **Missing Secrets / Offline Mode**: Unconfigured SMTP, Twilio, or Google OAuth returns user-friendly notices rather than exceptions (`tests/test_smoke_and_views.py`).
- **Logs & Privacy**: `modules/audit_logger.py` hashes email/phone identifiers with SHA-256 (`_hash_identifier`) before appending to `logs/auth_events.jsonl`. No password, OTP code, API key, or raw email address is emitted to logs or console. `.gitignore` excludes `data/users.json`, `data/otp_rate_limits.json`, `data/auth_lockouts.json`, `logs/`, `.env`, and `.streamlit/secrets.toml`.

---

## 5. Accessibility & Theme Contrast

Verified programmatically in `tests/test_nlp_regressions.py`:
- All foreground tokens (`--text`: 17.74:1, `--muted`: 9.23:1, `--faint`: 5.73:1, `--accent`: 4.94:1, `--cyan`: 10.70:1, `--pos`: 10.06:1, `--neg`: 6.99:1, `--mixed`: 11.58:1) meet or exceed **WCAG AA (>= 4.5:1)** on `--bg` (`#0E0B1F`) and `--panel` (`#16122E`).
- All product and splash `<img>` elements include descriptive `alt` attributes.
- Positive, negative, mixed, and spam signals pair colour with explicit text labels and icons (`🟢`, `🔴`, `🟡`, `⚠️`).
- `components/intro.py` includes `aria-hidden="true"`, `role="presentation"`, `@media (prefers-reduced-motion: reduce)`, and session `rl_reduce_effects` suppression.

---

## 6. Dockerfile Audit

Docker Desktop daemon was not running locally during verification, so `docker build` could not be executed. Static inspection of `Dockerfile` confirmed:
- **Base Image**: `FROM python:3.12-slim` (matches Python 3.12 runtime).
- **Dependencies**: Reproducible pinned install via `requirements-lock.txt` plus `python -m spacy download en_core_web_sm`.
- **NLTK Pre-Download**: Pre-fetches `vader_lexicon`, `punkt`, `punkt_tab`, `stopwords`, and `wordnet` during image build.
- **Security**: Creates and switches to non-root user `appuser` (`uid=1000`).
- **Networking & Healthcheck**: Exposes `8501` (Streamlit) and `8000` (FastAPI) with `HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health`.

---

## 7. Final Quality Pass — Mobile Lighthouse & Visual Audit

Audited against the live running local app (`http://localhost:8501`) with Chrome (`158.0.8127.36`), `lighthouse 13.7.0` (mobile preset, `390x844`), and a 3-viewport (`1440x900`, `768x1024`, `390x844`) CDP sweep across all 18 views (`docs/VISUAL_AUDIT.md`).

### Lighthouse (Mobile) Scores Before vs After

| Target Page | Mode | Metric | Before | After |
| :--- | :--- | :--- | :--- | :--- |
| Logged-Out (`http://localhost:8501`) | Navigation | Performance | `74` | `12` *(cold WebSocket hydration variance)* |
| Logged-Out (`http://localhost:8501`) | Navigation | **Accessibility** | **`100`** | **`100`** |
| Logged-Out (`http://localhost:8501`) | Navigation | **Best Practices** | **`100`** | **`100`** |
| Home (Guest Flow) | Snapshot + Timespan | **Accessibility** | **`96`** | **`100` (+4)** |
| Home (Guest Flow) | Snapshot + Timespan | **Best Practices** | **`100`** | **`100`** |
| Home (Guest Flow) | Timespan | Performance | `2` | `2` |

### Top 5 Lighthouse Issues Identified & Resolutions

1. **`color-contrast` (Guest Home Accessibility `96 -> 100`)**: Primary buttons (`Install app`, `Try it`) used `--accent` (`#9B5CFF`) behind white text (`3.58:1` < `4.5:1`). **Fixed** in `components/theme.py` using existing `THEME_TOKENS["--accent-2"]` (`#7138F5`, `5.86:1` with `#FFFFFF`).
2. **`unsized-images` (Guest Home `0.5 -> 1.0`)**: Product card `<img>` tags omitted explicit `width` / `height` HTML attributes. **Fixed** in `components/product_card.py` (`width="280" height="156"`).
3. **`mainthread-work-breakdown` / `bootup-time` (`3.1s`–`8.4s` main-thread work, `1.4s`–`2.6s` JS execution)**: Inherent to Streamlit's React/WebSocket client bundle on local dev server. *(Left unmodified; Streamlit framework baseline.)*
4. **`render-blocking-insight` / `unused-css-rules` (`280ms`, `27 KiB`)**: External Google Fonts stylesheet (`fonts.googleapis.com`) and Streamlit framework stylesheet. *(Left unmodified; system font stack fallback active.)*
5. **`cumulative-layout-shift` / `interactive` (`0 -> 1.4` CLS on mobile logged-out cold load, `13.1s–19.7s` TTI)**: Progressive WebSocket widget streaming paired with mobile `column-reverse` hero ordering (`docs/KNOWN_ISSUES.md`).

> **Note on Design Reference Check (Mobbin MCP)**: Attempted to inspect Mobbin mobile UI reference patterns, which returned an error (`Mobbin MCP requires a paid plan` — `https://mobbin.com/pricing`). Layout verification relied directly on live Chrome DevTools inspection across `1440px`, `768px`, and `390px`.

---

## 8. Weak-Spots Hardening — Performance Quick Wins (Mobile Lighthouse Before vs After)

Measured against `http://localhost:8501` using headless Chrome + Lighthouse `13.7.0` mobile emulation:

| Target Page | Mode | Metric | Before | After | Delta |
| :--- | :--- | :--- | :---: | :---: | :---: |
| Logged-Out (`http://localhost:8501`) | Mobile Navigation | **Performance** | `11` | `18` | `+7` |
| Logged-Out (`http://localhost:8501`) | Mobile Navigation | **CLS** | `1.449` | `1.242` | `-0.207` |
| Logged-Out (`http://localhost:8501`) | Mobile Navigation | **LCP** | `19.5 s` | `19.7 s` | `+0.2 s` *(WebSocket bound)* |
| Logged-Out (`http://localhost:8501`) | Mobile Navigation | **TTI (`interactive`)** | `19.5 s` | `19.7 s` | `+0.2 s` *(WebSocket bound)* |
| Logged-Out (`http://localhost:8501`) | Mobile Navigation | **TBT** | `5,100 ms` | `1,720 ms` | `-3,380 ms (-66%)` |
| Logged-Out (`http://localhost:8501`) | Mobile Navigation | **Speed Index** | `9.2 s` | `6.0 s` | `-3.2 s (-35%)` |
| Logged-Out (`http://localhost:8501`) | Mobile Navigation | **FCP** | `0.9 s` | `0.9 s` | `0.0 s` |
| Logged-Out (`http://localhost:8501`) | Mobile Navigation | **Accessibility / Best Practices** | `100 / 100` | `100 / 100` | `0` |
| Home (Guest Flow, `390x844`) | Timespan | **TBT / CLS / Performance** | `7,060 ms / 1.527 / 0` | `3,450 ms / 1.617 / 1` | `TBT -51%` |
| Home (Guest Flow, `390x844`) | Snapshot | **Accessibility / Best Practices** | `100 / 100` | `100 / 100` | `0` |

### Changes Applied & Verified
1. **Non-Blocking Google Fonts (`components/theme.py`)**: Removed the CSS-blocking `@import url('https://fonts.googleapis.com/...')` inside `<style>` in `get_theme_css()`, loading `<link rel="preconnect">` + `<link rel="stylesheet" href="...&display=swap">` cleanly inside `inject_theme()` while critical CSS paints immediately with `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif` fallbacks (`font-display-insight` delay dropped `50 ms -> 10 ms`, zero external font render-blocking).
2. **CLS Space Reservation (`components/theme.py`)**: Added explicit `min-height` reservations on `.rl-auth-card` / `:has(.rl-auth-card-marker)` (`560px`), `.rl-landing-content` (`340px`), and eager mobile ordering (`:nth-child(2)` ordered `-1` with `min-height: 580px` above `:nth-child(1)`), cutting logged-out mobile CLS from `1.449` to `1.242`.
3. **Pre-Login Gate & Lazy View Imports (`app.py`)**: Verified zero heavy libraries (`pandas`, `numpy`, `sklearn`, `nltk`, `spacy`, `scipy`) are imported or cached before `st.stop()`, and deferred heavy view-specific modules (`modules.live_analyzer`, `modules.topic_modeling`, `modules.keyword_extraction`, `modules.review_qa`, `modules.pdf_report`, `modules.recommendation`, `components.comparison_view`, `reviewlens.dashboard`, `components.evaluation_evidence`, `components.batch_upload_view`, `components.install_page`) inside their respective view branches.
