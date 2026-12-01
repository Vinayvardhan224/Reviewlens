# ReviewLens Pre-Submission Manual Release Checklist

Complete these manual checks after reviewing the local commits and pushing to GitHub:

## 1. Git Push & Live Streamlit Cloud Verification
- [ ] Review local commits (`git log pre-final-pass..HEAD --oneline`) and run `git push origin main`.
- [ ] Wait for Streamlit Community Cloud (`https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app`) to finish redeploying.
- [ ] Test the live cloud app in a fresh **Incognito** browser window:
  - [ ] Pure-CSS opening intro overlay plays once (~3 s) and cleanly reveals the login page without blocking clicks.
  - [ ] Email login, **Guest** login, **Create Account** flow, and **Sign Out** work cleanly.
  - [ ] Verify every navigation page: Home, Smartphones/Laptops/Headphones/Cameras, Product Details, Review Intelligence, Live Review Analyzer, Product Comparison (2 products, 3 products, mixed category guard), Smart Recommendations, Model Evaluation, Data Ingestion, Methodology & Privacy, Install App, Original Analytics Dashboard.

## 2. Streamlit Community Cloud Settings & Secrets
- [ ] Confirm app visibility is set to **Public** under *Share* settings.
- [ ] Set `REVIEWLENS_DEMO_MODE = "0"` (or unset) for real production behaviour; toggle `"1"` only if evaluator sandbox instant-demo login is desired during defense.
- [ ] Configure `[smtp]` secrets (`SMTP_USER`, `SMTP_PASS`) and optional `[auth.google]` / Twilio / `APK_URL` overrides in Streamlit Cloud **Secrets**.
- [ ] Click **Reboot app** after the final push and secrets update.

## 3. GitHub Pages PWA Deployment
- [ ] In GitHub **Actions**, trigger the **"Deploy ReviewLens PWA"** workflow (`.github/workflows/pages.yml`).
- [ ] Visit `https://vinayvardhan224.github.io/Reviewlens/` on phone and laptop (uninstall any old PWA copy first), then verify **Add to Home Screen / Install** and offline screen behavior.

## 4. Android APK Build & GitHub Release
- [ ] Build `app-release.apk` (signed release build) in Android Studio from `android/`.
- [ ] Create GitHub Release **`v1.0.0`** using `docs/RELEASE_NOTES_v1.0.0.md` and upload the APK named exact asset **`ReviewLens.apk`**.
- [ ] Test the direct release link (`https://github.com/Vinayvardhan224/Reviewlens/releases/latest/download/ReviewLens.apk`) on a real Android phone (`Install from unknown sources`, login via Email/Guest, basic browsing).

## 5. Final Submission Assets & Viva Prep
- [ ] Capture crisp live screenshots of **Home**, **Live Review Analyzer**, and **Product Comparison** into `share_assets/` (or slides/report).
- [ ] Record a short backup demo video covering the 3-minute walkthrough (`docs/DEMO_SCRIPT.md`).
- [ ] Replace `[add citation]` and `[Figure: ...]` placeholders in `docs/PROJECT_REPORT.md` when exporting your final `.docx` / `.pdf` report.
- [ ] Practise the 3-minute and 5-minute demo scripts (`docs/DEMO_SCRIPT.md`), 10-slide deck (`docs/PRESENTATION_OUTLINE.md`), and 40 Viva Q&A answers (`docs/VIVA_QA.md`).
- [ ] Freeze the code, save an offline `.zip` archive of the repository, test a fresh clone + `pip install -r requirements.txt` run once, and wake the live Streamlit Cloud link 15 minutes before presenting.
