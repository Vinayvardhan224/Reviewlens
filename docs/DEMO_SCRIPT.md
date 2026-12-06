# ReviewLens Live Demonstration Script (3-Min & 5-Min Versions)

Designed for project defense, viva panels, and live jury walkthroughs. Every step includes an explicit fallback so a network hiccup never stalls your presentation.

---

## Pre-demo checklist

- [ ] **Run the health check**: Execute `python scripts/health_check.py` (retries up to 90 s to wake the live cloud app and prints `OK` with response latency).
- [ ] **Open in incognito**: Launch `https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app` in an Incognito browser window so `intro_done` plays cleanly for first-time viewers.
- [ ] **Log in as Guest**: Click **Continue as Guest** on the single-render auth gate for a live demo without depending on Email OTP (use self sign-up during demos only when Gmail SMTP secrets are configured or Demo Mode is enabled).
- [ ] **Open Live Analyzer**: Navigate to **🧪 Live Review Analyzer**, click **✨ Try a sample** (or paste a mixed review), and confirm aspect clauses and highlights render immediately.
- [ ] **Check the installed app**: Open the pre-installed PWA (`https://vinayvardhan224.github.io/Reviewlens/`) or Android APK (`ReviewLens.apk`) on your phone to confirm mobile responsiveness and offline shell availability.
- [ ] **Local backup & screenshots ready**: Keep `streamlit run app.py` ready on `http://localhost:8501` and `share_assets/` open in a media folder if venue Wi-Fi drops.

---

## Version A: Crisp 3-Minute Demonstration (180 Seconds)

| Time | View / Clicks | Presenter Script | Fallback if Live Step Fails |
| :---: | :--- | :--- | :--- |
| **0:00 – 0:25** | Open Incognito tab -> watch 3s CSS intro reveal login page -> click **Try as guest →** (or **Continue as Guest**) | *"ReviewLens opens with a pure-CSS logo animation (zero JS, respects reduced motion) and gates heavy data behind a single-render auth layer. Let's enter as Guest."* | If Cloud sleeps >20 s: show `share_assets/reviewlens_login_desktop.png` and click into `localhost:8501` or play backup video. |
| **0:25 – 0:55** | Sidebar -> click **🧪 Live Review Analyzer** -> click **✨ Try a sample** or paste preset text -> click **🔬 Run Diagnostic** | *"Here we see word-level highlight badges, clause-level ABSA splitting positive battery from negative camera, 5-class emotion profiling, and the rating-mismatch signal."* | If slow rerun: show pre-captured analyzer output screenshot (`share_assets/reviewlens_live_analyzer.png`). |
| **0:55 – 1:35** | Sidebar -> click **🏠 Home** (`🏠 Product Explorer & Storefront`) -> click a phone -> view **📦 Product Details** -> return or click **⚔️ Product Comparison** (2 Smartphones) | *"Shoppers filter by department and INR budget, inspect NSS/CSAT tiles, and compare 2 or 3 products strictly within the same category. Notice `< 3` aspect mentions never win awards and narrow deltas show 'Too close to call'."* | If charts stall: show `share_assets/reviewlens_comparison.png` and `share_assets/reviewlens_analytics_dashboard.png`. |
| **1:35 – 2:15** | Sidebar -> click **📈 Model Evaluation** (`📈 Model Evaluation & Benchmarks`) -> scroll through Amazon UCSD table, SST-2, SemEval, Ott et al., and Error Analysis | *"Every number in this tab comes from evaluated test splits (`results/*.json`): 75.33% VADER accuracy vs 73.33% LogReg on Amazon reviews, 84.1% SemEval recall (54.5% precision), and 90.42% accuracy on Ott et al. spam—with domain-shift disclosures shown upfront."* | Show `results/cm_logistic_regression.png` and `README.md` generated tables. |
| **2:15 – 2:45** | Sidebar -> click **📲 Install app** (or open installed phone app / APK) -> show Android APK direct link & QR code | *"ReviewLens deploys as an installable PWA and standalone Android APK wrapper from GitHub Releases, plus 284 automated tests and FastAPI `/docs`."* | Show `share_assets/reviewlens_mobile_view.png` or open already-installed PWA/APK on phone. |
| **2:45 – 3:00** | Sidebar -> **📖 Methodology & Transparency** -> show **About / Privacy** & wrap up | *"All NLP executes locally—zero review text ever leaves to third-party LLM APIs. Thank you, happy to take questions."* | Summarize privacy guarantees directly from `README.md`. |

---

## Version B: Detailed 5-Minute Walkthrough (300 Seconds)

- **0:00 – 0:40 | Intro, Security Gate & Auth Flows**: Explain `components/intro.py` (`intro_done`, reduced-motion), `auth.py` gate before CSV load, PBKDF2-HMAC-SHA256 (600,000 iterations), 5-attempt persistent lockout, and Demo Mode isolation -> click **Continue as Guest**. *(Fallback: use `demo@reviewlens.com` in Demo Mode or switch to `localhost:8501`.)*
- **0:40 – 1:35 | Live Diagnostic Lab, Highlighting & Action Briefs**: In **🧪 Live Review Analyzer**, submit a mixed-aspect review with curly apostrophes (`It’s great battery, won’t lag, but screen flickers`), highlight positive/negative tokens, scroll to **6-Layer Requirement Actionability & Gherkin BDD Ticket**, and export Markdown. *(Fallback: run `python cli.py analyze` in terminal.)*
- **1:35 – 2:25 | Deep Review Intelligence & Extractive Q&A**: Select **🔍 Review Intelligence**, inspect NSS (`((pos-neg)/total)*100`), interactive LDA clusters (`k=2..6`), Ask a Question (`"How is battery life?"`) showing TF-IDF citations without LLMs, and export the **PDF Intelligence Dossier**. *(Fallback: show `reviewlens_analytics_dashboard.png`.)*
- **2:25 – 3:15 | Same-Category Product Comparison & Evidence Rules**: Open **⚔️ Product Comparison**, compare 2 Smartphones (then add a 3rd), explain `"Too close to call"` thresholds (`<10` reviews, 4:1 imbalance, `<=5` delta unless `>=15%` cheaper), and explain `<3` mention gating and differing specs table. *(Fallback: open **🎯 Smart Recommendations** table.)*
- **3:15 – 4:10 | Benchmarks, Excel/CSV Sample Upload & Saved Analyses**: Visit **📈 Model Evaluation & Benchmarks** (`results/model_comparison.json`, `results/fake_review_metrics.json`, DistilBERT reference rule, `error_analysis.csv`); then open **📂 Data Ingestion & Validator**, click **Use sample file (Sample data)** to load `data/sample_reviews.xlsx`, inspect the `"What we found"` summary and batch metrics, click **💾 Save this analysis**, open **💾 Saved Analyses**, and use **Compare with another saved item** to inspect two saved runs side by side. *(Fallback: show `results/cm_logistic_regression.png` & `results/cm_vader.png`.)*
- **4:10 – 5:00 | Cross-Platform Delivery, Privacy & Q&A**: Open **📲 Install App** (PWA + `ReviewLens.apk` sideload note + QR code), show **📖 Methodology & Transparency** (System Status + About/Privacy), and highlight **FastAPI** (`uvicorn api:app`) + `284` automated unit tests across `46` modules. *(Fallback: demo installed phone app directly.)*
