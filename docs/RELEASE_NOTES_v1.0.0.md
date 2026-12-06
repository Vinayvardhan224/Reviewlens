# ReviewLens v1.0.0 — Final Submission Release

Release assets: `ReviewLens.apk` (Android Capacitor Web Wrapper)  
Live Web App: [https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app](https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app)  
Progressive Web App (PWA): [https://vinayvardhan224.github.io/Reviewlens/](https://vinayvardhan224.github.io/Reviewlens/)

---

## What Is Included

1. **Explainable NLP Intelligence Platform (`app.py`, `reviewlens/`)**:
   - Real-time **Live Review Analyzer** with VADER polarity + consumer hardware modifiers, word-level explainability highlights, Plutchik-style emotion profiling, rating-mismatch alerts, SWOT synthesis, and 6-layer Vector-style Engineering Action Briefs.
   - **Category-Specific ABSA** for *Smartphones, Laptops, Headphones,* and *Cameras* with contrastive clause splitting (`but`, `however`, `although`), unique quote attribution, and `None` / `"Insufficient review data"` reporting when evidence is missing.
   - **Evidence-Gated Product Comparison**: Supports 2 or 3 products strictly inside one category, enforces `>= 3` mentions per aspect win, reports `"Too close to call"` on small/imbalanced/narrow samples, compares differing specifications, and renders multi-product radar charts.
   - **Unsupervised LDA Topic Modeling & Extractive Q&A**: Interactive `k = 2..6` clustering and TF-IDF citation Q&A running 100% locally with zero third-party LLM calls.
   - **Executive Exports & REST/CLI Interfaces**: 1-click ReportLab PDF dossiers, custom CSV batch analyzer (up to 5,000 rows), FastAPI microservice (`api.py`, Swagger `/docs`), and CLI (`cli.py`).

2. **Empirical Benchmarks (`results/*.json`, `data/`)**:
   - UCSD Amazon Electronics ($N=997$): VADER (`75.33%` acc, `0.4323` Macro F1) vs TF-IDF + Logistic Regression (`73.33%` acc, `0.4578` Macro F1).
   - Stanford SST-2 ($N=872$): TF-IDF + LogReg `81.31%` vs VADER `55.62%` (3-class exact) vs DistilBERT `91.3%` *(published HuggingFace/GLUE reference value)*.
   - SemEval-2014 Task 4 Laptops ($N=100$ sentences): `84.1%` recall, `54.5%` precision, `66.1%` F1.
   - Ott et al. Deceptive Opinion Spam ($N=1,600$): ExtraTrees `90.42%` test accuracy, `90.69%` F1.

3. **Security & Opening Experience**:
   - PBKDF2-HMAC-SHA256 (600,000 iterations), cryptographic salted SHA-256 OTP verification, 5-attempt persistent lockout, Demo Mode isolation (`DEMO_ACCOUNTS` + signups only), and a `< 6 KB` pure-CSS opening intro overlay respecting reduced motion.

---

## How to Install

### Android (`ReviewLens.apk`)
1. Download [**ReviewLens.apk**](https://github.com/Vinayvardhan224/Reviewlens/releases/latest/download/ReviewLens.apk) directly to your Android phone.
2. Tap the downloaded file and allow **"Install from unknown sources"** for your browser or File Manager.
3. Accept Android Play Protect's sideload prompt (shown for non-Play-Store APKs) to finish installation.
4. Inside the APK, sign in using **Email / Password**, **Email OTP**, or **Continue as Guest** *(Inside the installed app use email or Guest; Google sign-in works in the browser version).*

### Web / iPhone / Desktop (PWA)
- Open [https://vinayvardhan224.github.io/Reviewlens/](https://vinayvardhan224.github.io/Reviewlens/) (supports full Google OAuth):
  - **Android Chrome / Desktop Edge & Chrome**: Tap **Install ReviewLens** in the menu/address bar.
  - **iOS Safari**: Tap **Share (⎋)** -> **Add to Home Screen**.

---

## Known Issues

- **Streamlit Cloud Sleep**: Free-tier cloud containers hibernate when idle; first cold open takes up to ~30–60 s (the PWA splash retries for up to 90 s with a browser fallback link).
- **Temporary Storage Without Supabase**: Newly registered accounts (`data/users.json`) and saved analyses (`data/saved_analyses.json`) persist across Streamlit Cloud restarts only when `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` are configured; otherwise local files reset on container restart.
- **Google OAuth inside Installed App**: Blocked inside embedded WebViews/iframes (`disallowed_useragent`). Inside the installed app use email or Guest; Google sign-in works in the browser version.
- **Internet Required**: Both the PWA shell and `ReviewLens.apk` require active internet connectivity to communicate with the Streamlit Cloud backend.
- **Domain Shift & Language**: Models target English electronics reviews; fake-review classifier was trained on Ott et al. hotel reviews and VADER neutral F1 is weak (`0.0000` on Amazon held-out test set).
