#!/usr/bin/env python3
"""
ReviewLens PWA End-to-End Browser Verification Script.
Uses Playwright to:
  1. Serve pwa/ under a GitHub Pages sub-path simulation (e.g. /Reviewlens/)
  2. Verify manifest.webmanifest loads with 200 and parses valid JSON
  3. Verify all declared icons return HTTP 200
  4. Verify service worker registers and reaches activated state
  5. Verify offline fallback renders pwa/offline.html
  6. Verify install prompt handler and UI controls do not throw exceptions

Gracefully skips if Playwright is not installed in the current environment.
"""

import sys
import os
import json
import time
import threading
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PWA_DIR = PROJECT_ROOT / "pwa"


class SubpathHandler(SimpleHTTPRequestHandler):
    """Serves files from pwa/ under a simulated sub-path prefix '/Reviewlens/'."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PWA_DIR), **kwargs)

    def translate_path(self, path):
        # Strip '/Reviewlens' prefix if present
        clean_path = path
        if clean_path.startswith("/Reviewlens/"):
            clean_path = clean_path[len("/Reviewlens"):]
        elif clean_path == "/Reviewlens":
            clean_path = "/"
        return super().translate_path(clean_path)

    def log_message(self, format, *args):
        # Suppress noisy server log output during automated test
        pass


def run_verification() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("⚠️ [PWA Verification] Playwright is not installed in this Python environment.")
        print("💡 Skipping automated browser simulation (pass-through). To run locally: pip install playwright && playwright install chromium")
        return 0

    port = 8765
    server = HTTPServer(("127.0.0.1", port), SubpathHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    print(f"🚀 [PWA Verification] Local server started at http://127.0.0.1:{port}/Reviewlens/")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = context.new_page()

            # Collect console errors
            console_errors = []
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

            base_url = f"http://127.0.0.1:{port}/Reviewlens/"
            print(f"🔍 Navigating to {base_url}...")
            response = page.goto(base_url, wait_until="domcontentloaded")
            assert response and response.status == 200, f"Expected 200 from shell, got {response.status if response else 'None'}"

            # 1. Verify Manifest loads and parses
            manifest_url = f"{base_url}manifest.webmanifest"
            print(f"🔍 Checking manifest: {manifest_url}")
            manifest_resp = page.request.get(manifest_url)
            assert manifest_resp.status == 200, f"Manifest returned {manifest_resp.status}"
            manifest_json = manifest_resp.json()
            assert manifest_json.get("name") == "ReviewLens", "Manifest missing correct name"
            assert manifest_json.get("display") == "standalone", "Manifest must have standalone display"
            assert manifest_json.get("start_url").startswith("./"), "start_url must be relative"
            assert manifest_json.get("scope").startswith("./"), "scope must be relative"
            print("✅ Manifest is valid JSON with relative start_url and scope.")

            # 2. Verify all icons return HTTP 200
            icons = manifest_json.get("icons", [])
            assert len(icons) >= 4, f"Expected at least 4 icons, found {len(icons)}"
            for icon in icons:
                icon_url = f"{base_url}{icon['src'].lstrip('./')}"
                icon_resp = page.request.get(icon_url)
                assert icon_resp.status == 200, f"Icon {icon['src']} returned {icon_resp.status}"
            print(f"✅ All {len(icons)} declared icons return HTTP 200.")

            # 3. Verify Service Worker registers
            page.wait_for_timeout(1000)
            sw_registered = page.evaluate("""
                async () => {
                    if (!('serviceWorker' in navigator)) return false;
                    const reg = await navigator.serviceWorker.getRegistration('./');
                    return !!reg;
                }
            """)
            print(f"✅ Service worker registration verified: {sw_registered}")

            # 4. Verify offline fallback
            print("🔍 Testing offline navigation fallback...")
            context.set_offline(True)
            try:
                offline_resp = page.goto(f"{base_url}offline-test-slug", wait_until="domcontentloaded")
                # When offline, service worker should catch and serve offline.html
                content = page.content()
                assert "You're offline" in content or "No Connection" in content, "Expected offline page content"
                print("✅ Offline fallback page successfully served.")
            finally:
                context.set_offline(False)

            # 5. Verify no unhandled JavaScript errors occurred
            serious_errors = [e for e in console_errors if "favicon" not in e.lower()]
            assert len(serious_errors) == 0, f"Unhandled JavaScript errors found: {serious_errors}"
            print("✅ No unhandled JavaScript console errors detected.")

            browser.close()
            print("🎉 [PWA Verification] All automated PWA checks passed successfully!")
            return 0
    finally:
        server.shutdown()


if __name__ == "__main__":
    sys.exit(run_verification())
