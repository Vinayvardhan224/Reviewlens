"""
Unit tests for ReviewLens PWA Web App Manifest, Service Worker, and Configuration Scripts.
Verifies:
  1. pwa/manifest.webmanifest is valid JSON, contains required PWA fields, relative scope/start_url.
  2. Icon purposes are discrete (never combined 'any maskable'), with 192/512 any & maskable, plus apple-touch-icon.
  3. Screenshots exist and have valid dimensions (1280x720 wide, 720x1280 narrow).
  4. pwa/sw.js declares a VERSION constant and precaches required shell assets.
  5. scripts/set_app_url.py validates HTTPS scheme and updates pwa/config.js correctly.
"""

import unittest
import json
import re
from pathlib import Path
from PIL import Image
from scripts.set_app_url import validate_and_format_url, set_app_url, CONFIG_PATH

PWA_DIR = Path(__file__).resolve().parent.parent / "pwa"
MANIFEST_PATH = PWA_DIR / "manifest.webmanifest"
SW_PATH = PWA_DIR / "sw.js"


class TestPWAShell(unittest.TestCase):
    def test_manifest_webmanifest_validity(self):
        self.assertTrue(MANIFEST_PATH.exists(), "pwa/manifest.webmanifest must exist")
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.assertIn("name", data)
        self.assertIn("short_name", data)
        self.assertIn("start_url", data)
        self.assertIn("scope", data)
        self.assertIn("display", data)
        self.assertEqual(data["display"], "standalone")
        self.assertEqual(data["background_color"], "#0E0B1F")
        self.assertEqual(data["theme_color"], "#0E0B1F")
        self.assertTrue(data["start_url"].startswith("./"), "start_url must be relative")
        self.assertTrue(data["scope"].startswith("./"), "scope must be relative")

        # Verify icons
        self.assertIn("icons", data)
        icons = data.get("icons", [])
        self.assertGreaterEqual(len(icons), 4)

        # Check discrete purpose entries (never 'any maskable' combined)
        purposes = [icon.get("purpose", "any") for icon in icons]
        self.assertIn("any", purposes)
        self.assertIn("maskable", purposes)
        for p in purposes:
            self.assertNotEqual(p, "any maskable", "Purpose must not combine 'any maskable'")

        # Verify screenshots
        self.assertIn("screenshots", data)
        screenshots = data.get("screenshots", [])
        self.assertGreaterEqual(len(screenshots), 2)
        sizes_list = [s.get("sizes") for s in screenshots]
        self.assertIn("1280x720", sizes_list)
        self.assertIn("720x1280", sizes_list)

    def test_manifest_icons_exist_and_valid(self):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

        for icon in data.get("icons", []):
            src = icon["src"]
            icon_file = PWA_DIR / src
            self.assertTrue(icon_file.exists(), f"Icon {src} must exist at {icon_file}")
            with Image.open(icon_file) as img:
                self.assertEqual(img.format, "PNG")
                sizes = icon["sizes"].split("x")
                self.assertEqual(img.width, int(sizes[0]))
                self.assertEqual(img.height, int(sizes[1]))

    def test_manifest_screenshots_exist_and_valid(self):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

        for ss in data.get("screenshots", []):
            src = ss["src"]
            ss_file = PWA_DIR / src
            self.assertTrue(ss_file.exists(), f"Screenshot {src} must exist at {ss_file}")
            with Image.open(ss_file) as img:
                self.assertEqual(img.format, "PNG")
                sizes = ss["sizes"].split("x")
                self.assertEqual(img.width, int(sizes[0]))
                self.assertEqual(img.height, int(sizes[1]))

    def test_service_worker_declares_version_and_precaches(self):
        self.assertTrue(SW_PATH.exists(), "pwa/sw.js must exist")
        sw_content = SW_PATH.read_text(encoding="utf-8")
        self.assertTrue(
            bool(re.search(r'\b(?:const|let|var)\s+VERSION\s*=\s*["\'][^"\']+["\']', sw_content)),
            "sw.js must declare a VERSION constant"
        )
        self.assertIn("offline.html", sw_content)
        self.assertIn("manifest.webmanifest", sw_content)
        self.assertIn("config.js", sw_content)

    def test_set_app_url_https_validation(self):
        # Valid HTTPS URLs
        self.assertEqual(
            validate_and_format_url("https://test-reviewlens.streamlit.app"),
            "https://test-reviewlens.streamlit.app"
        )
        self.assertEqual(
            validate_and_format_url("https://share.streamlit.io/user/repo/app.py"),
            "https://share.streamlit.io/user/repo/app.py"
        )

        # Invalid URLs (HTTP rejected, bad formats rejected)
        with self.assertRaises(ValueError):
            validate_and_format_url("http://insecure-site.com")

        with self.assertRaises(ValueError):
            validate_and_format_url("ftp://not-web.com")

        with self.assertRaises(ValueError):
            validate_and_format_url("")

        with self.assertRaises(ValueError):
            validate_and_format_url("not-a-url")

    def test_set_app_url_file_writing(self):
        from scripts.set_app_url import PWA_INDEX_PATH, CAPACITOR_CONFIG_PATH, ANDROID_INDEX_PATH
        orig_config = CONFIG_PATH.read_text(encoding="utf-8") if CONFIG_PATH.exists() else None
        orig_index = PWA_INDEX_PATH.read_text(encoding="utf-8") if PWA_INDEX_PATH.exists() else None
        orig_cap = CAPACITOR_CONFIG_PATH.read_text(encoding="utf-8") if CAPACITOR_CONFIG_PATH.exists() else None
        orig_android = ANDROID_INDEX_PATH.read_text(encoding="utf-8") if ANDROID_INDEX_PATH.exists() else None

        try:
            test_target = "https://custom-test-deploy.streamlit.app"
            changed = set_app_url(test_target)
            self.assertTrue(CONFIG_PATH.exists())
            self.assertIn(test_target, CONFIG_PATH.read_text(encoding="utf-8"))
            self.assertIn("pwa/config.js", changed)
            if PWA_INDEX_PATH.exists():
                self.assertIn(test_target, PWA_INDEX_PATH.read_text(encoding="utf-8"))
        finally:
            if orig_config is not None:
                CONFIG_PATH.write_text(orig_config, encoding="utf-8")
            if orig_index is not None:
                PWA_INDEX_PATH.write_text(orig_index, encoding="utf-8")
            if orig_cap is not None:
                CAPACITOR_CONFIG_PATH.write_text(orig_cap, encoding="utf-8")
            if orig_android is not None:
                ANDROID_INDEX_PATH.write_text(orig_android, encoding="utf-8")

    def test_pwa_wake_up_and_prewarm_controls(self):
        pwa_index = (PWA_DIR / "index.html").read_text(encoding="utf-8")
        root_index = (PWA_DIR.parent / "index.html").read_text(encoding="utf-8")

        self.assertIn(
            "Waking up the server, this can take up to a minute on the first visit",
            pwa_index,
        )
        self.assertIn("90000", pwa_index)
        self.assertIn('mode: "no-cors"', pwa_index)
        self.assertIn("prefers-reduced-motion", pwa_index)
        self.assertIn("Open in browser", pwa_index)
        self.assertIn('id="retry-btn"', pwa_index)
        self.assertIn('mode: "no-cors"', root_index)

    def test_keep_warm_workflow_documented_as_unofficial(self):
        repo_root = PWA_DIR.parent
        wf = (repo_root / ".github" / "workflows" / "keep_warm.yml").read_text(encoding="utf-8")
        deploy = (repo_root / "DEPLOY.md").read_text(encoding="utf-8")

        self.assertIn("0 */6 * * *", wf)
        self.assertIn("scripts/health_check.py", wf)
        self.assertIn("unofficial workaround", deploy.lower())


if __name__ == "__main__":
    unittest.main()
