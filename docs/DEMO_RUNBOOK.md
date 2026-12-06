# ReviewLens Demo Runbook (Exact Clicks, Expected Outputs & Fallbacks)

Follow this linear sequence for a smooth 3–5 minute live demonstration or jury walkthrough. Keep a local backup server (`streamlit run app.py --server.port 8501`) and `share_assets/` open in a second window before starting.

## Pre-Flight (Before Walking On Stage)

| Step | Action | Expected Result | Fallback |
| :---: | :--- | :--- | :--- |
| **0.1** | Run `python scripts/health_check.py` | Prints `OK` and HTTP response latency within 90 s | Launch local backup: `streamlit run app.py --server.port 8501` |
| **0.2** | Run `python scripts/check_deployment.py` | Exits `0` with all pre-flight checks passing | Review failing check output and resolve before demo |
| **0.3** | Open Incognito browser window to target URL | Clean first-time visit with no stale cookies or cached session | Append `/?` or open `http://localhost:8501` in Incognito |

---

## Live Walkthrough Sequence

| Step | Exact Clicks / Inputs | Expected Result | Fallback if Slow / Blocked |
| :---: | :--- | :--- | :--- |
| **1. Opening Intro & Auth Gate** | Load app -> wait 3 s (or click **Skip ›**) -> click **Continue as Guest** | Intro overlay fades cleanly into split hero + single Sign-In card; clicking Guest loads Home workspace | Show `share_assets/reviewlens_login_desktop.png`; click **Try as guest →** on left hero |
| **2. Home & Storefront Discovery** | Inspect **New: compare up to 3 products side by side** banner -> click **Smartphones** radio chip | Filters catalog to curated smartphones with INR pricing, discounts, and `★` demo ratings | Switch directly via sidebar `SHOP` -> **📱 Smartphones** |
| **3. Live Review Analyzer + Sample** | Sidebar -> click **🧪 Live Review Analyzer** -> click **✨ Try a sample** -> wait 1 s (or click **🔬 Run Diagnostic**) | Populates mixed smartphone review; displays VADER sentiment card, `AUTHENTIC` vs spam card, Plutchik emotion distribution, and word-level highlights | Use preset button **📱 Mixed Smartphone** or show `share_assets/reviewlens_live_analyzer.png` |
| **4. Aspect Evidence Inspection** | Scroll to **Clause Breakdown** / navigate to **🔍 Review Intelligence** -> click any **Evidence** expander (e.g. `Evidence — Camera`) | Expands sentence-level aspect quotes with polarity scores (`pos` / `neg`), confidence badges, and zero cross-aspect duplicate quotes | Show `share_assets/reviewlens_analytics_dashboard.png` |
| **5. Side-by-Side Product Comparison** | On **🏠 Home** or **📱 Smartphones**, click **⚔️ Compare** on two smartphones (e.g. *Galaxy S24 FE* and *iPhone 15 Pro Max*) -> sidebar **Compare selected →** | Renders **Best pick** verdict (or `"Too close to call"` notice), `"The Catch"` trade-off, radar chart, aspect progress bars (`>= 3` mentions rule), and differing specs table | Select two smartphones directly from dropdowns on **⚔️ Product Comparison** or show `share_assets/reviewlens_comparison.png` |
| **6. Save Analysis & PDF Export** | *If signed in (verified email / Google / Demo Mode):* click **💾 Save this analysis** -> open **💾 Saved Analyses** -> click **Download PDF** *(Note: Guests see `"Sign in to save analyses"` by design; use **🔍 Review Intelligence** -> **Download Executive PDF Report** for immediate guest PDF download)* | Displays `"Saved ... to Saved Analyses"`, lists run newest-first under `💾 Saved Analyses`, and downloads a valid multi-section `.pdf` dossier | When Gmail SMTP is unconfigured and `REVIEWLENS_DEMO_MODE="0"`, demonstrate with **Continue as Guest** and trigger Executive PDF download directly from **🔍 Review Intelligence** |
| **7. Batch Upload & Schema Validator** | Sidebar -> `RESEARCH` -> **📂 Data Ingestion** -> click **Use sample file (Sample data)** | Loads bundled `data/sample_reviews.xlsx`, prints `"What we found"` load summary, runs batch ABSA, and flags any non-English rows | Click **Download sample file (.xlsx)** to show formatted schema or explain uploaded validation errors |
| **8. Model Evaluation & Benchmarks** | Sidebar -> `RESEARCH` -> **📈 Model Evaluation** | Renders dataset sample sizes, summary metrics (`results/model_comparison.json` & `results/fake_review_metrics.json`), TF-IDF + LogReg confusion matrix (`75.33%` VADER vs `73.33%` LogReg, `90.42%` Ott et al. spam), 10 `error_analysis.csv` examples, and Limitations tile | Show `results/cm_logistic_regression.png` and `README.md` benchmark tables |
| **9. PWA / Mobile View** | Sidebar -> **📲 Install app** (or show phone browser/PWA launched with `?embed=true&app=1`) | Shows zero-install PWA steps, APK card/QR when release exists, and hides install prompts cleanly when already running inside `?app=1` | Show `share_assets/reviewlens_mobile_view.png` or open pre-installed PWA shortcut on phone |
