# ReviewLens Android Native App (Capacitor)

This directory contains the Capacitor configuration and assets for building the standalone native **ReviewLens Android Application (`.apk`)**.

The native wrapper encapsulates ReviewLens in an immersive hardware-accelerated container styled with the ReviewLens dark purple palette (`#0E0B1F`), featuring a native splash screen and direct connection to the live NLP engine.

---

## 📋 Prerequisites

Before building the Android APK, ensure your development machine has:

1. **Node.js**: Version 18.x or 20.x LTS ([Download Node.js](https://nodejs.org/)).
2. **Android Studio**: Android Studio Hedgehog (2023.1.1), Iguana, Koala, or newer ([Download Android Studio](https://developer.android.com/studio)).
   - During Android Studio setup, ensure the following components are installed via **SDK Manager**:
     - **Android SDK Platform** (API level 33 or 34 recommended)
     - **Android SDK Build-Tools**
     - **Android SDK Command-line Tools**
   - Java Development Kit (JDK 17 or 21) is bundled with Android Studio.

---

## 🚀 Step-by-Step Build Instructions

### 1. Install Node Dependencies
Open a terminal in this directory (`android/`) and install Capacitor packages:
```bash
cd android
npm install
```

### 2. Initialize the Android Native Project
Generate the native Gradle Android project:
```bash
npx cap add android
```
*(This creates the `android/android/` native directory containing `app/`, `build.gradle`, and the Android manifest).*

### 3. Synchronize Web Config and Plugins
Sync the Capacitor configuration and splash screen plugins into the native project:
```bash
npx cap sync
```

### 4. Open Project in Android Studio
Open the native project inside Android Studio:
```bash
npx cap open android
```
*Alternatively, launch Android Studio, click **Open**, and navigate to the `android/android` directory.*
Allow Gradle 1–2 minutes to index dependencies and sync the build model.

### 5. Build the Debug APK
In Android Studio:
1. Navigate to the top menu: **Build** > **Build Bundle(s) / APK(s)** > **Build APK(s)**.
2. Android Studio will compile the app and display a popup: *"APK(s) generated successfully for 1 module: app"*. Click **locate** to reveal the `.apk` file.

---

## 📍 Where the APK is Saved

- **Debug APK Location**:
  ```text
  android/android/app/build/outputs/apk/debug/app-debug.apk
  ```

---

## 🔐 How to Sign a Release APK

For production distribution and sideloading without debug warnings, create a signed release APK:

### Option A: Via Android Studio GUI (Recommended)
1. In Android Studio, go to the menu: **Build** > **Generate Signed Bundle / APK...**
2. Choose **APK** and click **Next**.
3. **Key store path**: Click *Create new...* (or select an existing `.keystore` / `.jks` file).
   - Provide a keystore password, alias name (e.g., `reviewlens`), and key password.
   - Fill in validity (e.g., 25 years).
4. Click **Next**, choose **release** build variant.
5. Check both **V1 (Jar Signature)** and **V2 (Full APK Signature)**.
6. Click **Finish**.
7. Your production APK will be generated at:
   ```text
   android/android/app/build/outputs/apk/release/app-release.apk
   ```

### Option B: Via Command Line (CLI)
1. Generate a keystore using `keytool`:
   ```bash
   keytool -genkey -v -keystore reviewlens-release.keystore -alias reviewlens -keyalg RSA -keysize 2048 -validity 10000
   ```
2. Build the unsigned release APK:
   ```bash
   cd android/android
   ./gradlew assembleRelease
   ```
3. Align and sign the APK with `zipalign` and `apksigner` (from Android SDK build-tools):
   ```bash
   zipalign -v -p 4 app/build/outputs/apk/release/app-release-unsigned.apk reviewlens-aligned.apk
   apksigner sign --ks reviewlens-release.keystore --out app-release.apk reviewlens-aligned.apk
   ```

---

## 📲 Installing on Your Android Phone

1. Transfer `app-debug.apk` or `app-release.apk` to your phone via USB cable, Google Drive, or local download.
2. Tap the `.apk` file in your phone's File Manager.
3. If prompted with *"For your security, your phone is not allowed to install unknown apps from this source"*, tap **Settings** and toggle **"Allow from this source"** (Install from unknown sources).
4. Tap **Install** and launch **ReviewLens**!

---

## ⚠️ Important Note: Google Sign-in in Android WebView

> [!WARNING]
> **Google OAuth Limitation in Embedded WebViews (`Error 403: disallowed_useragent`)**:
> Google's authentication security policies strictly block OAuth authorization flows initiated from inside embedded mobile WebViews to protect credentials against man-in-the-middle attacks.
> 
> **How this affects ReviewLens in the APK**:
> - If you click *"Continue with Google"*, Google will return `Error: 403 disallowed_useragent`.
> - **Supported Auth Methods in APK**: Use **Email OTP (Gmail SMTP)**, **Mobile SMS OTP (Twilio)**, **Master Password**, or **Try as Guest**—all of which function with 100% fidelity inside the APK.
> - For Google OIDC single sign-on, use the **Progressive Web App (PWA)** in standard Google Chrome (via "Add to Home screen") or the browser version.
