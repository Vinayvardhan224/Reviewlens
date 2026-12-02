# ReviewLens Progressive Web App (PWA) Shell

This directory contains the standalone Progressive Web App (PWA) distribution shell for ReviewLens, designed for hosting on **GitHub Pages** (`https://<user>.github.io/<repo>/`) or any static web host.

The shell embeds the live ReviewLens Streamlit engine in an immersive, standalone, hardware-accelerated viewport with offline fallback, safe-area support, and responsive install controls across **Android**, **iOS (iPhone/iPad)**, and **Desktop (Chrome/Edge/Brave)**.

---

## 📁 Directory Structure

```text
pwa/
├── index.html              # Responsive shell container embedding Streamlit via secure iframe
├── config.js               # Network-first configuration defining APP_URL target
├── manifest.webmanifest    # W3C Web App Manifest (relative start_url, scope, icons & screenshots)
├── sw.js                   # Service worker (versioned cache v3, stale-while-revalidate, offline fallback)
├── offline.html            # Dark-purple branded offline notification page
├── icons/                  # 192px/512px standard and maskable icons + 180px apple-touch-icon
└── screenshots/            # 1280x720 wide (desktop) and 720x1280 narrow (mobile) screenshots
```

---

## ⚙️ 1. Configuring the App URL

To configure the live Streamlit destination URL embedded inside the PWA shell, run the helper script from the repository root:

```bash
python scripts/set_app_url.py https://YOUR-APP.streamlit.app
```

This validates the HTTPS protocol and updates `pwa/config.js`. The service worker fetches `config.js` using a **network-first** strategy, ensuring target changes take effect immediately without clearing browser cache.

---

## 🚀 2. Deploying to GitHub Pages

1. Navigate to your GitHub repository: **Settings** > **Pages**.
2. Under **Build and deployment** > **Source**, select **GitHub Actions**.
3. Push changes to `main` (or run the workflow manually):
   - Any commit affecting `pwa/**` automatically triggers the `.github/workflows/pages.yml` workflow.
   - Alternatively, go to **Actions** > **Deploy ReviewLens PWA to GitHub Pages** > **Run workflow**.
4. Your PWA will be published at:
   ```text
   https://vinayvardhan224.github.io/Reviewlens/
   ```

---

## 📲 3. Installation Guide Across Platforms

### 🤖 Android (Google Chrome)
1. Open `https://vinayvardhan224.github.io/Reviewlens/` in Chrome.
2. Tap the floating **"📲 Install app"** button at the bottom-right, or tap the browser menu (⋮) > **"Install app"** / **"Add to Home screen"**.
3. Confirm **Install**. ReviewLens will appear in your app drawer and home screen as a standalone application.

### 🍎 iPhone / iPad (Safari)
1. Open `https://vinayvardhan224.github.io/Reviewlens/` in **Safari**.
2. Tap the **Share** button (box with an upward arrow) in the bottom navigation bar.
3. Scroll down and tap **"Add to Home Screen"**.
4. Tap **Add** in the top-right corner.

### 💻 Desktop (Chrome, Microsoft Edge, Brave)
1. Open `https://vinayvardhan224.github.io/Reviewlens/` in Chrome or Edge.
2. Click the **Install** icon in the address bar (computer monitor with a down arrow), or click the floating **"📲 Install app"** button.
3. ReviewLens runs in an independent desktop window with taskbar and Alt+Tab integration.

---

## 📦 4. Packaging an Android APK with PWABuilder

To generate an installable Android APK without installing Android Studio:
1. Ensure your PWA is deployed and live on GitHub Pages.
2. Open **[pwabuilder.com](https://www.pwabuilder.com/)** and enter your GitHub Pages URL:
   ```text
   https://vinayvardhan224.github.io/Reviewlens/
   ```
3. Click **Start**. Review the PWA score (Manifest, Service Worker, and Security will all score green).
4. Click **Package for Stores** > **Google Play / Android**.
5. Set:
   - **Package ID**: `com.reviewlens.app`
   - **App Name**: `ReviewLens`
   - **Display Mode**: `Standalone`
   - **Theme & Background Color**: `#0E0B1F`
6. Click **Generate Package** and download the resulting `.zip` file containing `app-release-signed.apk` (or `app-debug.apk`).
7. Sideload the APK onto your Android device and enable *"Install from unknown sources"*.

For complete detailed steps, see [`scripts/build_apk_help.md`](../scripts/build_apk_help.md).

---

## ⚠️ 5. Known Limitations & Good to Know

1. **Requires Internet Connection**: ReviewLens performs deep NLP analysis (ABSA, VADER, scikit-learn models) in real-time. Offline usage is limited to the branded offline notification screen.
2. **Free Cloud Hosting Sleep**: If hosted on free tiers (like Streamlit Community Cloud), the container may sleep after periods of inactivity and take ~30 seconds to wake up. The PWA shell includes a built-in 20-second timeout rescue with a **"Retry"** button and an **"Open full app"** direct link.
3. **Google Sign-In Inside Iframe / WebView**: Google blocks OAuth sign-ins inside third-party iframes and embedded WebViews (`Error 403: disallowed_useragent`). For authentication inside the PWA, please use **Email OTP**, **SMS OTP**, **Password**, or **Guest Mode**. For Google Sign-In, click the top-right **"Open in browser ↗"** button to open the web version directly in your browser.
4. **"Built with Streamlit" Chrome & App Mode (`?embed=true&app=1`)**: The "Built with Streamlit" bar only appears when ReviewLens is opened in a normal browser tab. Both the installed PWA (`pwa/index.html` / `pwa/config.js`) and Android APK wrapper append `?embed=true&app=1` to the loaded Streamlit URL, suppressing the embed bar and hiding in-app **Install app** / **Download APK** prompts while running inside the installed app.
