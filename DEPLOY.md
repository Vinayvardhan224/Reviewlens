# ReviewLens Deployment Guide

This document describes how to deploy ReviewLens across supported hosting targets: Streamlit Community Cloud, Docker / Docker Compose, and GitHub Pages (Progressive Web App Shell).

---

## 1. Streamlit Community Cloud (Recommended)

1. Fork or push this repository to your GitHub account (`https://github.com/Vinayvardhan224/Reviewlens`).
2. Navigate to [share.streamlit.io](https://share.streamlit.io/) and click **"New app"**.
3. Select:
   - **Repository**: `Vinayvardhan224/Reviewlens`
   - **Branch**: `main`
   - **Main file path**: `app.py`
4. Expand **Advanced settings** > **Secrets** and paste your secrets configuration from `.streamlit/secrets.toml.example`:
   ```toml
   # Authentication Secrets
   REVIEWLENS_DEMO_MODE = "0"
   PBKDF2_ITERATIONS = "600000"

   # Gmail SMTP for Email OTP Verification
   SMTP_HOST = "smtp.gmail.com"
   SMTP_PORT = 465
   SMTP_USER = "your-app-email@gmail.com"
   SMTP_APP_PASSWORD = "xxxx xxxx xxxx xxxx"

   # Twilio for SMS Mobile OTP (Optional)
   TWILIO_ACCOUNT_SID = "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
   TWILIO_AUTH_TOKEN = "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
   TWILIO_PHONE_NUMBER = "+1234567890"

   # Streamlit Native Google OIDC Login (Optional)
   [auth]
   redirect_uri = "https://your-app.streamlit.app/oauth2callback"
   cookie_secret = "generate-a-secure-32-byte-hex-string"

   [auth.google]
   client_id = "your-client-id.apps.googleusercontent.com"
   client_secret = "GOCSPX-xxxxxxxxxxxxxxxxxxxxxxxx"
   server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
   ```
5. Click **Deploy!**. Streamlit Cloud will automatically build dependencies from `requirements.txt` and launch the platform.

### Enabling Email OTP Verification (Gmail App Password)

New account creation, password resets, and legacy unverified-account upgrades require a 6-digit email OTP (5-minute expiry, 3 attempts, 60 s cooldown, 5 sends/hour, 100/day global cap):

1. Open your Google Account -> **Security** and turn on **2-Step Verification**.
2. Open **Security -> App passwords** (`https://myaccount.google.com/apppasswords`), create a new App Password (e.g. `ReviewLens`), and copy the 16-character password.
3. Add the following keys to `.streamlit/secrets.toml` locally (git-ignored) or **Streamlit Cloud -> App Settings -> Secrets** (never commit secrets):
   ```toml
   SMTP_HOST = "smtp.gmail.com"
   SMTP_PORT = 465
   SMTP_USER = "your-app-email@gmail.com"
   SMTP_APP_PASSWORD = "xxxx xxxx xxxx xxxx"
   ```
   *(If `SMTP_*` keys are unset and `REVIEWLENS_DEMO_MODE="0"`, new email sign-ups are refused politely and users are directed to **Continue as Guest** or **Google Sign-In**. Only verified accounts with `email_verified_at` display `Verified Member` / `Email verified`; legacy unverified records log in as `Member (unverified)` and can verify from their profile.)*

### Enabling Google OAuth / Sign-In (Google Cloud Console Setup)

ReviewLens already implements native Streamlit OIDC (`st.login` / `st.user` / `st.logout`) with `Authlib`. To turn on live Google Sign-In:

1. Open [Google Cloud Console](https://console.cloud.google.com/apis/credentials) -> **APIs & Services** -> **OAuth consent screen** (configure External or Internal app name `ReviewLens` + `email` & `profile` scopes).
2. Under **Credentials** -> **+ Create Credentials** -> **OAuth client ID** -> **Web application**.
3. Add **Authorized redirect URIs**:
   - Local development: `http://localhost:8501/oauth2callback`
   - Live Streamlit Cloud: `https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app/oauth2callback`
4. Generate a 32-byte `cookie_secret`:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
5. Paste `[auth]` and `[auth.google]` (matching your host's `redirect_uri`) into `.streamlit/secrets.toml` locally (never commit it) or **Streamlit Cloud -> App Settings -> Secrets**:
   ```toml
   [auth.google]
   client_id = "your-client-id.apps.googleusercontent.com"
   client_secret = "GOCSPX-xxxxxxxxxxxxxxxxxxxxxxxx"
   server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
   client_kwargs = { prompt = "select_account" }
   ```
   *(If the consent screen is in **Testing** mode, add allowed Gmail addresses under **Test users**, or publish the app. Inside the installed app use email or Guest; Google sign-in works in the browser version.)*

### Permanent Accounts & Saved Analyses (Optional Supabase)

By default on free Streamlit Community Cloud, local files (`data/users.json`, `data/saved_analyses.json`) reset whenever the container restarts. To persist accounts and saved analyses across restarts:

1. Create a free project at **[https://supabase.com/](https://supabase.com/)**.
2. Open the **SQL Editor** in your Supabase project and execute `sql/supabase_schema.sql` (creates `users` and `saved_analyses` with indexes and Row Level Security enabled with zero public policies).
3. Copy your project's **Project URL** (`SUPABASE_URL`) and **`service_role` secret key** (`SUPABASE_SERVICE_KEY`) from **Project Settings -> API**.
4. Add both keys to **Streamlit Cloud -> App Settings -> Secrets** (or `.streamlit/secrets.toml` locally — **NEVER commit `SUPABASE_SERVICE_KEY` to GitHub**):
   ```toml
   SUPABASE_URL = "https://your-project-ref.supabase.co"
   SUPABASE_SERVICE_KEY = "eyJhbGciOi..."
   ```
5. Optional migration of existing local JSON records:
   ```bash
   python scripts/migrate_json_to_supabase.py          # Dry-run summary
   python scripts/migrate_json_to_supabase.py --apply  # Copy to Supabase
   ```
   If Supabase is unreachable or unconfigured, ReviewLens automatically falls back to local JSON files (`Local file (temporary)`) without crashing.

> [!TIP]
> **Streamlit Sharing Access Control**:
> If you see a Streamlit sign-in before ReviewLens, set the app's Sharing to public in your Streamlit Cloud app settings (Settings > Sharing > Viewer access > Public).

> [!NOTE]
> **Ephemeral Filesystem on Free Streamlit Community Cloud**:
> Files written to disk on Streamlit Community Cloud (such as `data/users.json` and `data/otp_rate_limits.json`) reside on an ephemeral container filesystem and reset whenever the container sleeps or reboots. This is completely standard and safe for demonstrations and academic presentations. For persistent production accounts across deployments, connect ReviewLens to an external cloud database (e.g., Supabase PostgreSQL, Firebase, or MongoDB Atlas).

> [!NOTE]
> **Health Probe & Scheduled Keep-Warm (Unofficial Workaround)**:
> ReviewLens includes `scripts/health_check.py` (retries `APP_URL` for up to 90 s with backoff) and `.github/workflows/keep_warm.yml` (runs every 6 hours and via manual `workflow_dispatch`). This is an **unofficial workaround** to reduce cold-start wake times; free Streamlit Community Cloud hosting can still put the container to sleep after inactivity or platform restarts. Run `python scripts/health_check.py` right before any live demo.

> [!IMPORTANT]
> **Mobile SMS OTP (Twilio) Caveats**:
> SMS verification is completely optional. A Twilio trial account can only dispatch SMS to verified personal phone numbers. Furthermore, commercial SMS delivery to Indian phone numbers (`+91`) requires mandatory TRAI DLT registration and pre-approved sender headers. For frictionless evaluation, use Email OTP (Gmail SMTP) or Demo Sandbox mode (`REVIEWLENS_DEMO_MODE=1`).

---

## 2. Docker & Docker Compose Deployment

ReviewLens provides containerized deployments for both the interactive Streamlit dashboard (`8501`) and the FastAPI REST microservice (`8000`).

### Single-Command Start:
```bash
docker compose up -d --build
```

### Services:
- **Streamlit Web UI**: `http://localhost:8501` (with automated healthcheck at `/_stcore/health`)
- **FastAPI REST API**: `http://localhost:8000` (with automated healthcheck at `/health`)
- **Interactive Swagger Docs**: `http://localhost:8000/docs`

---

## 3. Progressive Web App (PWA) on GitHub Pages

The `pwa/` folder contains a standalone Progressive Web App shell that can be installed on iOS, Android, and Desktop:

1. Enable **GitHub Pages** in your repository settings:
   - Go to your repository on GitHub: **Settings** > **Pages**
   - Under **Build and deployment** > **Source**, choose **GitHub Actions**
2. Deploy the PWA via manual workflow run:
   - Go to the **Actions** tab on GitHub
   - Select **Deploy ReviewLens PWA to GitHub Pages** in the left sidebar
   - Click **Run workflow** > select branch `main` > click **Run workflow**
3. Configure the PWA target URL (defaults to `https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app`):
   ```bash
   python scripts/set_app_url.py https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app
   ```
4. **Live GitHub Pages URL**:
   ```text
   https://vinayvardhan224.github.io/Reviewlens/
   ```
   Users visiting this URL can click **"Install App"** to install ReviewLens directly to their home screen or desktop. Automatic deployments trigger whenever changes in `pwa/**` are pushed to `main`.

---

## 4. Local Quick Start

### Windows:
Double-click `run_reviewlens.bat` or run:
```cmd
run_reviewlens.bat
```

### Linux / macOS:
```bash
chmod +x run_reviewlens.sh
./run_reviewlens.sh
```

### Running Tests:
```bash
python -m unittest discover tests
```

---

## 5. Android APK (Capacitor & PWABuilder)

ReviewLens can be packaged into a standalone native Android application (`.apk`) using either **Capacitor** (locally via Android Studio) or **PWABuilder** (cloud-based Trusted Web Activity).

### Option A: Local Capacitor Build (`android/`)
1. **Prerequisites**: Node.js (v18+), Android Studio with Android SDK API 33/34 and Build-Tools.
2. **Setup and Sync**:
   ```bash
   cd android
   npm install
   npx cap add android
   npx cap sync
   ```
3. **Build in Android Studio**:
   - Run `npx cap open android`
   - In Android Studio menu: **Build** > **Build Bundle(s) / APK(s)** > **Build APK(s)**.
   - Debug APK is generated at:
     ```text
     android/android/app/build/outputs/apk/debug/app-debug.apk
     ```
4. **Release Signing**:
   - Create keystore via `keytool -genkey -v -keystore reviewlens.keystore -alias reviewlens -keyalg RSA -keysize 2048 -validity 10000`
   - Use **Build** > **Generate Signed Bundle / APK** in Android Studio to sign the release APK (`app-release.apk`).
5. Complete documentation is available in [android/README.md](android/README.md).

### Option B: Cloud-Based PWABuilder (Zero Local Setup)
- Follow the step-by-step guide in [scripts/build_apk_help.md](scripts/build_apk_help.md).
- Visit [pwabuilder.com](https://www.pwabuilder.com/), enter your live ReviewLens URL (`https://reviewlens-9k8vcvrrt97d99gtjoddvq.streamlit.app`), and generate a signed Trusted Web Activity (TWA) package.

### Configuring Direct APK Download in Streamlit UI:
To expose a direct **"Download APK"** button on the Install App page and the Download dialog:
1. Host your compiled `.apk` file (e.g., GitHub Releases, AWS S3, or Supabase Storage).
2. Add the URL to your Streamlit secrets (`.streamlit/secrets.toml` or Streamlit Cloud Secrets):
   ```toml
   APK_URL = "https://github.com/Vinayvardhan224/Reviewlens/releases/download/v1.0.0/ReviewLens.apk"
   ```
3. When `APK_URL` is set, ReviewLens displays a prominent **"Download APK"** button and sideload instructions. If unset, the button is safely hidden.

> [!NOTE]
> **Streamlit "Built with Streamlit" Bar & App Mode (`?embed=true&app=1`)**:
> The default **"Built with Streamlit"** footer/bar only appears when the app is opened directly in a normal browser tab. Both the installed PWA (`pwa/index.html` / `pwa/config.js`) and Android wrapper (`android/capacitor.config.json` / `android/www/index.html`) load the Streamlit app with `?embed=true&app=1`, which hides Streamlit's embed bar and hides browser-only **Install app** / **Download APK** / **Open installable version** controls inside the app.

> [!NOTE]
> **Android Installation (Sideloading)**:
> Open the downloaded APK on your phone and enable *"Install from unknown sources"* (or *"Allow from this source"*).
> **iPhone Users**: Apple iOS does not support sideloaded APK files; iPhone and iPad users should use Safari's **"Add to Home Screen"** to install the Progressive Web App.

> [!WARNING]
> **Google Sign-in in Android WebView**:
> Google disallows OAuth sign-in inside embedded mobile WebViews (`Error 403: disallowed_useragent`). When using the APK, authenticate using **Email OTP**, **SMS OTP**, **Password**, or **Guest Mode**. For Google Single Sign-On, use the Progressive Web App in Chrome.

