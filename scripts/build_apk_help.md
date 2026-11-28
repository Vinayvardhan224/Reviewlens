# Building ReviewLens Android APK with PWABuilder (Zero-Setup Alternative)

If you do not have Node.js or Android Studio installed, you can generate a production-ready Android APK in **under 2 minutes** using **PWABuilder**—Microsoft's official, open-source Progressive Web App packaging engine ([pwabuilder.com](https://www.pwabuilder.com/)).

PWABuilder generates a **Trusted Web Activity (TWA)** APK, which wraps ReviewLens in a hardware-accelerated Chrome Custom Tab container.

---

## 🚀 Step-by-Step PWABuilder Guide

### Step 1: Ensure Your App / PWA is Publicly Accessible
PWABuilder's online crawler requires a live HTTPS URL to parse your web manifest and icons:
- **Streamlit Community Cloud URL**: `https://reviewlens.streamlit.app`
- **Or GitHub Pages PWA URL**: `https://vinayvardhan224.github.io/Reviewlens/`

---

### Step 2: Audit Your PWA on PWABuilder
1. Open your desktop or mobile browser and navigate to **[https://www.pwabuilder.com/](https://www.pwabuilder.com/)**.
2. Paste your live ReviewLens URL into the input field:
   ```text
   https://reviewlens.streamlit.app
   ```
3. Click **Start**.
4. PWABuilder will scan the site. You should see high scores across:
   - ✅ **Manifest**: Name, icons (192px and 512px), theme color (`#0E0B1F`), background color (`#0E0B1F`), and display mode (`standalone`).
   - ✅ **Service Worker**: PWA caching and offline fallback support.
   - ✅ **Security**: Enforced HTTPS.

---

### Step 3: Configure the Android Package
1. Click the **"Package for Stores"** button in the top-right corner.
2. Locate the **Google Play / Android** card and click **"Generate Package"**.
3. In the Android configuration panel, verify/customize the metadata:
   - **Package ID / App ID**: `com.reviewlens.app`
   - **App Name**: `ReviewLens`
   - **Short Name**: `ReviewLens`
   - **Theme Color**: `#0E0B1F`
   - **Nav Bar Color**: `#0E0B1F`
   - **Background Color**: `#0E0B1F`
   - **Display Mode**: `Standalone`
   - **Splash Screen**: Enabled with `#0E0B1F` background.
   - **Signing Key**:
     - For direct sideloading testing: Select **"Test Key"** (generates an installable debug APK).
     - For Google Play submission: Select **"Create New"** to download your keystore.

---

### Step 4: Download and Extract the Android Package
1. Click **"Download Package"** or **"Generate APK"**.
2. PWABuilder will package your APK in the cloud and download a `.zip` archive (e.g., `ReviewLens-android.zip`).
3. Extract the `.zip` archive on your computer. Inside you will find:
   - `app-release-signed.apk` (or `app-debug.apk`)
   - `assetlinks.json` (Digital Asset Links verification file)

---

### Step 5: Install on Android (Sideloading)
1. Transfer the `.apk` file to your Android smartphone (via USB, email attachment, Google Drive, or local storage).
2. Tap the `.apk` file to install.
3. If prompted:
   - *"Do you want to install this application?"* -> Tap **Install**.
   - If blocked by Play Protect, tap **Install anyway** (standard for sideloaded test APKs).
   - If prompted for permissions, enable **"Allow from this source"** (Install from unknown sources).
4. Launch ReviewLens directly from your app drawer!

---

## 💡 Advantage of PWABuilder TWA over Basic WebViews

Unlike standard Android WebViews (which block Google OAuth with `Error 403: disallowed_useragent`), a Trusted Web Activity (TWA) runs on top of the device's installed Google Chrome engine. This means:
1. **Google Sign-In Works**: Standard Google single sign-on can function if your domain hosts `/.well-known/assetlinks.json`.
2. **Instant Performance**: Automatic hardware acceleration and latest V8 JavaScript optimizations.
3. **No SDK Overhead**: No need to download 10+ GB of Android SDKs or Gradle build tools on your local computer.
