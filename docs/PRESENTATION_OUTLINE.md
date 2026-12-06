# ReviewLens 10-Slide Presentation Outline & Speaker Notes

Target duration: **8–10 minutes** (or condense Slide 3 for 5-minute pitches).

---

### Slide 1: Title & Problem Statement
- **Visual**: ReviewLens logo (`share_assets/logo-full-dark.png`) + key problem graphic (*"One 4.2★ star rating hides conflicting flaws"*).
- **Bullets**:
  - Shoppers face hundreds of unstructured reviews and misleading average ratings.
  - Star-text contradictions and repetitive promotional templates distort trust.
- **Speaker Notes**: *"Online shoppers rarely read 200 reviews before buying. A 4.2-star phone can still have terrible battery drain. ReviewLens turns raw text into transparent, aspect-level buying evidence."*

### Slide 2: Proposed Solution — ReviewLens Overview
- **Visual**: Screenshot of Desktop Login & Hero (`share_assets/reviewlens_login_desktop.png`).
- **Bullets**:
  - Local-first explainable NLP (no third-party LLM API calls).
  - Multi-interface platform: Streamlit UI, FastAPI REST (`/docs`), CLI, PWA & Android APK.
- **Speaker Notes**: *"ReviewLens computes every score locally in Python so user review data stays private, combining shopping intelligence, live diagnostics, and model evaluation benchmarks."*

### Slide 3: Live System Walkthrough (Demo Highlights)
- **Visual**: Aspect Sentiment Screenshot (`share_assets/reviewlens_analytics_dashboard.png`) / live app tab.
- **Bullets**:
  - Live Review Analyzer: word-level polarity highlights, emotions, 6-layer Action Briefs.
  - Same-Category Product Comparison: 2 or 3 products, `>= 3` mention gate, `"Too close to call"`.
- **Speaker Notes**: Walkthrough Guest login -> Live Analyzer -> Product Comparison -> Model Evaluation -> Install App (follow `docs/DEMO_SCRIPT.md`).

### Slide 4: System Architecture & Tech Stack
- **Visual**: Mermaid flow diagram (Auth Gate -> `@st.cache_data` -> NLP Core + UI + FastAPI + CLI).
- **Bullets**:
  - Frontend / API: Streamlit, Plotly, FastAPI + Uvicorn, ReportLab PDF.
  - Core NLP: NLTK (VADER), spaCy (`en_core_web_sm`), scikit-learn (TF-IDF, LogReg, ExtraTrees, LDA).
- **Speaker Notes**: *"Notice how the auth gate runs before dataset loading, and `@st.cache_data` ensures CSVs load once (~0.95s) and page switches stay responsive (~1.47s)."*

### Slide 5: Explainable NLP Pipeline & Decision Math
- **Visual**: Clause-splitting flow (*"Battery is great, BUT camera is terrible"* -> `+100` vs `-100`).
- **Bullets**:
  - Curly-quote normalization + 3-token negation window + contrastive clause splitting.
  - $\text{NSS} = \frac{\text{Pos} - \text{Neg}}{\text{Total}} \times 100$ (`None` when 0 mentions).
  - Composite Score = $0.30\,\text{Rating\%} + 0.45\,\text{NSS}_{\text{norm}} + 0.25\,\text{CSAT\%}$.
- **Speaker Notes**: *"We never invent a neutral score for missing features. When mentions are absent or `< 3`, the UI explicitly tells shoppers there aren't enough reviews."*

### Slide 6: Empirical Evaluation Results (Honest Benchmarks)
- **Visual**: Confusion matrices (`results/cm_logistic_regression.png`, `results/cm_vader.png`) + results table.
- **Bullets**:
  - **UCSD Amazon Electronics (`N=997`, 150 test)**: VADER `75.33%` acc / `0.4323` Macro F1 vs LogReg `73.33%` acc / `0.4578` Macro F1.
  - **SST-2 (`N=872`)**: LogReg `81.31%` vs VADER `55.62%` (3-class) vs DistilBERT `91.3%` `[Published Reference]`.
  - **SemEval-2014 Laptops**: `84.1%` recall, `54.5%` precision (`66.1%` F1).
  - **Ott et al. Spam (`N=1,600`)**: ExtraTrees `90.42%` acc, `90.69%` F1 (`105 TN, 112 TP`).
- **Speaker Notes**: *"We explicitly separate local computations from published DistilBERT reference values and show real failure cases from `error_analysis.csv`—like sarcasm, negation scope, and missing spaces."*

### Slide 7: Security & Privacy Engineering
- **Visual**: Shield workflow diagram (PBKDF2 600k -> Salted SHA-256 OTP -> Lockout -> Audit Log).
- **Bullets**:
  - OWASP PBKDF2-HMAC-SHA256 (`600,000` iterations) + atomic `os.fsync`/`os.replace` writes.
  - 5-attempt persistent lockout, OTP rate caps, constant-time `hmac.compare_digest`.
  - SHA-256 hashed identifiers in `logs/auth_events.jsonl`; Demo OTP isolated from real resets.
- **Speaker Notes**: *"Even if demo mode is enabled for evaluation, mock code `123456` cannot reset any non-demo account, and zero plaintext passwords or emails touch logs."*

### Slide 8: Deployment, PWA & Android APK
- **Visual**: Mobile screenshot (`share_assets/reviewlens_mobile_view.png`) + QR install view.
- **Bullets**:
  - Cloud: Streamlit Community Cloud (`streamlit_app.py`) + Docker (`python:3.12-slim`, non-root `appuser`).
  - Mobile: GitHub Pages PWA (offline service worker fallback) + Capacitor Android APK (`ReviewLens.apk`).
  - Quality: `284` automated unit tests across `46` modules + pre-flight deployment checker.
- **Speaker Notes**: *"ReviewLens adapts cleanly to 390px phones, supports reduced-motion accessibility, and installs via Chrome/Safari PWA or direct Android APK download."*

### Slide 9: Honest Limitations & Academic Disclosures
- **Visual**: Clean 2-column Limitation Matrix.
- **Bullets**:
  - Small demo storefront (`12` products, `101` reviews); English-only lexicons.
  - Weak VADER neutral F1 (`0.0000` on Amazon split); `54.5%` syntactic aspect precision.
  - Hotel-to-electronics domain shift on Ott et al. spam classifier.
  - Temporary local storage (`users.json` / `saved_analyses.json`) resets on Streamlit Cloud unless optional Supabase storage is configured; APK needs internet & inside the installed app Google sign-in requires the browser version.
- **Speaker Notes**: *"Being honest about boundaries—domain shift, small storefront sample size, and cloud container storage—is just as important as the working features."*

### Slide 10: Future Work & Conclusion
- **Visual**: Roadmap timeline (`VPS Scaling` -> `Unified NLP Package` -> `Hinglish` -> `E-Commerce Spam Corpus`).
- **Bullets**:
  - Enable Supabase/PostgreSQL in production secrets or deploy on a persistent VPS alongside background workers.
  - Merge `modules/` and `reviewlens/` helpers cleanly; add Hindi/Hinglish code-mixed NLP.
  - Fine-tune lightweight neutral/sarcasm classifiers on domain-matched e-commerce corpora.
- **Speaker Notes**: *"ReviewLens proves that classical explainable NLP paired with strict statistical evidence guards and solid software engineering delivers transparent buying assistance today—and a clear roadmap for production tomorrow. Thank you!"*
