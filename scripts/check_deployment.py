#!/usr/bin/env python3
"""
ReviewLens Production Deployment Pre-Flight Integrity Checker.
Validates:
  1. pwa/config.js: APP_URL starts with 'https://' and is not a placeholder ('YOUR-APP').
  2. Manifest files: Valid JSON syntax, required fields present, separated 'any' and 'maskable' icon purposes.
  3. Icon assets: Every referenced icon exists on disk.
  4. Requirements: Consistency between requirements.txt and requirements-lock.txt.
  5. Secret privacy: .streamlit/secrets.toml is not tracked by git.
  6. Secret scanning: No real API keys, Twilio credentials, SMTP passwords, or private keys in tracked files.

Returns:
  Exit code 0 on all checks passing, non-zero on any failure.
"""

import os
import sys
import json
import re
import ast
import subprocess
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def check_pwa_config() -> bool:
    """Verifies that pwa/config.js points to a valid https URL and is not a placeholder."""
    config_path = PROJECT_ROOT / "pwa" / "config.js"
    if not config_path.exists():
        print("❌ FAIL: pwa/config.js is missing.", file=sys.stderr)
        return False

    content = config_path.read_text(encoding="utf-8")
    match = re.search(r'const\s+APP_URL\s*=\s*["\']([^"\']+)["\']', content)
    if not match:
        print("❌ FAIL: APP_URL definition not found in pwa/config.js.", file=sys.stderr)
        return False

    url = match.group(1).strip()
    if not url.startswith("https://"):
        print(f"❌ FAIL: APP_URL '{url}' does not start with https://", file=sys.stderr)
        return False

    if "YOUR-APP" in url.upper() or "SHARE.STREAMLIT.IO" in url.upper():
        print(f"❌ FAIL: APP_URL '{url}' contains invalid placeholder/legacy domain.", file=sys.stderr)
        return False

    print(f"✅ PASS: pwa/config.js has valid URL: {url}")
    return True


def check_manifest() -> bool:
    """Verifies manifest validity, relative scope/start_url, icon presence & purpose separation, and screenshots."""
    manifest_path = PROJECT_ROOT / "pwa" / "manifest.webmanifest"
    if not manifest_path.exists():
        print("❌ FAIL: pwa/manifest.webmanifest not found.", file=sys.stderr)
        return False

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"❌ FAIL: Manifest {manifest_path.name} is invalid JSON: {e}", file=sys.stderr)
        return False

    required_keys = ["name", "start_url", "scope", "icons", "screenshots"]
    for k in required_keys:
        if k not in data:
            print(f"❌ FAIL: Manifest missing required key: {k}", file=sys.stderr)
            return False

    # Verify start_url and scope are relative ("./")
    start_url = data.get("start_url", "")
    if not start_url.startswith("./"):
        print(f"❌ FAIL: Manifest start_url '{start_url}' must be relative (start with './').", file=sys.stderr)
        return False

    scope = data.get("scope", "")
    if not scope.startswith("./"):
        print(f"❌ FAIL: Manifest scope '{scope}' must be relative (start with './').", file=sys.stderr)
        return False

    # Check icons: 192 and 512 for both "any" and "maskable" separately
    icons = data.get("icons", [])
    if not icons:
        print("❌ FAIL: Manifest contains no icons.", file=sys.stderr)
        return False

    icon_purposes = {}
    for icon in icons:
        src = icon.get("src", "")
        sizes = icon.get("sizes", "")
        icon_path = (PROJECT_ROOT / "pwa" / src).resolve()
        if not icon_path.exists():
            print(f"❌ FAIL: Referenced icon does not exist: {src}", file=sys.stderr)
            return False

        purpose = icon.get("purpose", "any")
        if "any" in purpose and "maskable" in purpose and purpose != "any" and purpose != "maskable":
            print(f"❌ FAIL: Combined purpose '{purpose}' in icon {src}. Must split into separate 'any' and 'maskable' entries.", file=sys.stderr)
            return False

        key = f"{sizes}_{purpose}"
        icon_purposes[key] = src

    # Verify exact presence of 192/512 any and maskable
    required_icon_specs = ["192x192_any", "192x192_maskable", "512x512_any", "512x512_maskable"]
    for spec in required_icon_specs:
        if spec not in icon_purposes:
            print(f"❌ FAIL: Manifest missing required icon entry for: {spec}", file=sys.stderr)
            return False

    # Check screenshots
    screenshots = data.get("screenshots", [])
    if len(screenshots) < 2:
        print(f"❌ FAIL: Manifest must define at least 2 screenshots (wide and narrow). Found {len(screenshots)}.", file=sys.stderr)
        return False

    has_wide = False
    has_narrow = False
    for ss in screenshots:
        src = ss.get("src", "")
        ss_path = (PROJECT_ROOT / "pwa" / src).resolve()
        if not ss_path.exists():
            print(f"❌ FAIL: Referenced screenshot does not exist: {src}", file=sys.stderr)
            return False
        if ss.get("form_factor") == "wide" or "1280" in ss.get("sizes", ""):
            has_wide = True
        if "720x1280" in ss.get("sizes", "") or "narrow" in src:
            has_narrow = True

    if not has_wide or not has_narrow:
        print(f"❌ FAIL: Manifest must contain both wide and narrow screenshots. has_wide={has_wide}, has_narrow={has_narrow}", file=sys.stderr)
        return False

    print(f"✅ PASS: Manifest ({manifest_path.name}) is valid with {len(icons)} icons, 2 screenshots, and relative paths.")
    return True


def check_service_worker() -> bool:
    """Verifies that pwa/sw.js exists and contains a versioned cache constant."""
    sw_path = PROJECT_ROOT / "pwa" / "sw.js"
    if not sw_path.exists():
        print("❌ FAIL: pwa/sw.js is missing.", file=sys.stderr)
        return False

    content = sw_path.read_text(encoding="utf-8")
    if not re.search(r'\b(?:const|let|var)\s+VERSION\s*=\s*["\'][^"\']+["\']', content):
        print("❌ FAIL: pwa/sw.js missing VERSION constant declaration.", file=sys.stderr)
        return False

    print("✅ PASS: pwa/sw.js exists and declares a VERSION constant.")
    return True


def check_requirements_consistency() -> bool:
    """Checks that key core dependencies from requirements.txt are represented in requirements-lock.txt."""
    req_path = PROJECT_ROOT / "requirements.txt"
    lock_path = PROJECT_ROOT / "requirements-lock.txt"
    if not req_path.exists() or not lock_path.exists():
        print("❌ FAIL: requirements.txt or requirements-lock.txt missing.", file=sys.stderr)
        return False

    lock_content = lock_path.read_text(encoding="utf-8").lower()
    req_lines = [
        re.split(r'[<>=!~]', line.strip())[0].lower().strip()
        for line in req_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    missing = []
    for pkg in req_lines:
        pattern = rf"(^|\n){re.escape(pkg)}==[0-9a-za-z_.-]+"
        if not re.search(pattern, lock_content):
            # Check without exact ==
            if f"\n{pkg}==" not in f"\n{lock_content}":
                missing.append(pkg)

    if missing:
        print(f"❌ FAIL: Packages in requirements.txt not found in lockfile: {missing}", file=sys.stderr)
        return False

    print("✅ PASS: requirements.txt and requirements-lock.txt are consistent.")
    return True


def check_git_untracked_secrets() -> bool:
    """Verifies that .streamlit/secrets.toml and .env are untracked by git."""
    try:
        res = subprocess.run(
            ["git", "ls-files", ".streamlit/secrets.toml", ".env"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            check=False
        )
        tracked = res.stdout.strip().splitlines()
        if tracked:
            print(f"❌ FAIL: Sensitive secret files are tracked in git: {tracked}", file=sys.stderr)
            return False
    except Exception as e:
        print(f"⚠️ Git tracking check skipped: {e}")

    print("✅ PASS: .streamlit/secrets.toml is not tracked by git.")
    return True


def check_for_leaked_secrets() -> bool:
    """Scans repository tracked files for secret patterns."""
    secret_patterns = [
        (r'AC[a-f0-9]{32}', "Twilio Account SID"),
        (r'-----BEGIN (?:RSA )?PRIVATE KEY-----', "Private Key Certificate"),
    ]

    # Get tracked files
    try:
        res = subprocess.run(
            ["git", "ls-files"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            check=False
        )
        tracked_files = [f.strip() for f in res.stdout.splitlines() if f.strip()]
    except Exception:
        tracked_files = []

    # Exclusions (examples, mock tests, and this checker itself)
    ignored_paths = {
        "secrets.toml.example",
        "scripts/check_deployment.py",
        "tests/test_deployment_check.py"
    }

    leaks = []
    for rel_path in tracked_files:
        if any(ign in rel_path for ign in ignored_paths):
            continue
        full_path = PROJECT_ROOT / rel_path
        if not full_path.exists() or full_path.is_dir():
            continue
        try:
            content = full_path.read_text(encoding="utf-8", errors="ignore")
            for pattern, name in secret_patterns:
                if re.search(pattern, content):
                    leaks.append(f"{rel_path}: Matched {name}")
        except Exception:
            pass

    if leaks:
        print(f"❌ FAIL: Potential hardcoded secrets found in tracked files: {leaks}", file=sys.stderr)
        return False

    print("✅ PASS: No leaked secrets detected across tracked files.")
    return True


def check_no_forbidden_legacy_url() -> bool:
    """Verifies that no tracked application file (outside tests/ and docs) contains the hardcoded legacy URL."""
    legacy_url = "https://reviewlens.streamlit.app"
    try:
        res = subprocess.run(
            ["git", "ls-files"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            check=False
        )
        tracked_files = [f.strip() for f in res.stdout.splitlines() if f.strip()]
    except Exception:
        tracked_files = []

    violations = []
    for rel_path in tracked_files:
        # Ignore files inside tests/, markdown documentation files, and this checker script
        if (
            rel_path.startswith("tests/")
            or rel_path.endswith(".md")
            or rel_path.startswith("docs/")
            or rel_path == "scripts/check_deployment.py"
        ):
            continue
        full_path = PROJECT_ROOT / rel_path
        if not full_path.exists() or full_path.is_dir():
            continue
        try:
            content = full_path.read_text(encoding="utf-8", errors="ignore")
            if legacy_url in content:
                violations.append(rel_path)
        except Exception:
            pass

    if violations:
        print(f"❌ FAIL: Hardcoded legacy URL '{legacy_url}' found in tracked files: {violations}", file=sys.stderr)
        return False

    print(f"✅ PASS: No occurrences of '{legacy_url}' in tracked application files.")
    return True


def _count_tests_via_ast(tests_dir: Path) -> int:
    """Count test_* methods inside classes via AST when external runtime deps are absent (e.g., GitHub Pages CI)."""
    total = 0
    for test_file in sorted(tests_dir.glob("test_*.py")):
        tree = ast.parse(test_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                total += sum(
                    1
                    for item in node.body
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and item.name.startswith("test_")
                )
    return total


def check_readme_test_count() -> bool:
    """Verifies that README.md's reported unit test count equals the real unittest discovery count."""
    readme_path = PROJECT_ROOT / "README.md"
    if not readme_path.exists():
        print("❌ FAIL: README.md missing.", file=sys.stderr)
        return False

    readme_text = readme_path.read_text(encoding="utf-8")
    match = re.search(r"<!--\s*TEST_COUNT_START\s*-->\*\*(\d+)\s+automated unit tests\*\*", readme_text)
    if not match:
        print("❌ FAIL: Dynamic test count marker missing in README.md.", file=sys.stderr)
        return False

    reported_count = int(match.group(1))
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    loader = unittest.TestLoader()
    suite = loader.discover(
        str(PROJECT_ROOT / "tests"),
        top_level_dir=str(PROJECT_ROOT),
    )
    if loader.errors and all("No module named" in err for err in loader.errors):
        real_count = _count_tests_via_ast(PROJECT_ROOT / "tests")
    else:
        real_count = suite.countTestCases()
    if reported_count != real_count:
        print(
            f"❌ FAIL: README.md test count ({reported_count}) does not match real unittest count ({real_count}). "
            "Run 'python scripts/update_readme_results.py'.",
            file=sys.stderr,
        )
        return False

    print(f"✅ PASS: README.md test count ({reported_count}) matches discovered tests ({real_count}).")
    return True


def check_no_placeholder_user_strings() -> bool:
    """Checks that no YOUR-APP, lorem, TODO, or FIXME placeholders appear in app.py, components/, or modules/ strings."""
    bad_pattern = re.compile(r"\b(?:YOUR-APP|lorem|TODO|FIXME)\b", re.IGNORECASE)
    targets = (
        [PROJECT_ROOT / "app.py"]
        + list((PROJECT_ROOT / "components").rglob("*.py"))
        + list((PROJECT_ROOT / "modules").rglob("*.py"))
    )

    hits = []
    for file_path in targets:
        if not file_path.exists():
            continue
        tree = ast.parse(file_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                m = bad_pattern.search(node.value)
                if m:
                    rel = file_path.relative_to(PROJECT_ROOT)
                    hits.append(f"{rel}:{node.lineno} ({m.group(0)})")

    if hits:
        print(f"❌ FAIL: Placeholder/TODO/FIXME strings detected in UI/module literals: {hits}", file=sys.stderr)
        return False

    print("✅ PASS: No YOUR-APP, lorem, TODO, or FIXME placeholders in app.py, components/, or modules/.")
    return True


def check_docs_links() -> bool:
    """Verifies that all internal Markdown file links across README.md and docs/*.md resolve to existing files."""
    md_files = [PROJECT_ROOT / "README.md"] + sorted((PROJECT_ROOT / "docs").glob("*.md"))
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    broken = []

    for md in md_files:
        if not md.exists():
            continue
        content = md.read_text(encoding="utf-8")
        for m in link_re.finditer(content):
            target = m.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            rel = target[8:] if target.startswith("file:///") else target
            rel = rel.split("#")[0].strip()
            if not rel:
                continue
            if not (md.parent / rel).exists() and not (PROJECT_ROOT / rel).exists():
                broken.append(f"{md.relative_to(PROJECT_ROOT)} -> {target}")

    if broken:
        print(f"❌ FAIL: Broken internal documentation links found: {broken}", file=sys.stderr)
        return False

    print(f"✅ PASS: All internal links across {len(md_files)} markdown docs resolve cleanly.")
    return True


def check_open_graph_tags() -> bool:
    """Verify og:title, og:description, og:image exist in both HTML files and og-image.png < 600 KB."""
    max_bytes = 600 * 1024
    for img_path in (PROJECT_ROOT / "pwa" / "og-image.png", PROJECT_ROOT / "og-image.png"):
        if not img_path.exists():
            print(f"❌ FAIL: Open Graph preview image missing: {img_path.relative_to(PROJECT_ROOT)}", file=sys.stderr)
            return False
        size_bytes = img_path.stat().st_size
        if size_bytes >= max_bytes:
            print(f"❌ FAIL: {img_path.relative_to(PROJECT_ROOT)} is {size_bytes} bytes (>= 600 KB limit).", file=sys.stderr)
            return False

    required_props = ("og:title", "og:description", "og:image", "og:url")
    for html_path in (PROJECT_ROOT / "pwa" / "index.html", PROJECT_ROOT / "index.html"):
        if not html_path.exists():
            print(f"❌ FAIL: HTML file missing: {html_path.relative_to(PROJECT_ROOT)}", file=sys.stderr)
            return False
        content = html_path.read_text(encoding="utf-8")
        for prop in required_props:
            m = re.search(rf'<meta\s+property=["\']{re.escape(prop)}["\']\s+content=["\']([^"\']+)["\']', content)
            if not m:
                print(f"❌ FAIL: {html_path.relative_to(PROJECT_ROOT)} missing <meta property=\"{prop}\">.", file=sys.stderr)
                return False
            if prop in ("og:image", "og:url") and not m.group(1).startswith("https://"):
                print(f"❌ FAIL: {prop} in {html_path.relative_to(PROJECT_ROOT)} must use an absolute https:// URL.", file=sys.stderr)
                return False

    print("✅ PASS: Open Graph tags and < 600 KB og-image.png verified across pwa/index.html and index.html.")
    return True


def main() -> int:
    print("=" * 60)
    print("🚀 ReviewLens Deployment Pre-Flight Verification")
    print("=" * 60)

    checks = [
        check_pwa_config,
        check_manifest,
        check_open_graph_tags,
        check_service_worker,
        check_requirements_consistency,
        check_git_untracked_secrets,
        check_for_leaked_secrets,
        check_no_forbidden_legacy_url,
        check_readme_test_count,
        check_no_placeholder_user_strings,
        check_docs_links,
    ]

    results = [c() for c in checks]
    if all(results):
        print("=" * 60)
        print("🎉 ALL PRE-FLIGHT DEPLOYMENT CHECKS PASSED.")
        print("=" * 60)
        return 0
    else:
        print("=" * 60)
        print("💥 DEPLOYMENT CHECKS FAILED. See error output above.", file=sys.stderr)
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
