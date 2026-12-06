# Changelog

All notable changes for the ReviewLens v1.0.0 submission freeze pass are documented below.

## [v1.0.0] - 2026-12-06 (Final Freeze Pass)

### Security & Authentication
- Enforced mandatory email OTP verification for all new email sign-ups (`register_user()` -> `complete_user_registration()`), removing direct unverified account creation (`modules/auth.py`).
- Refused email registration cleanly when SMTP is unconfigured and `REVIEWLENS_DEMO_MODE="0"` without storing or logging secrets, passwords, or OTP codes; restricted sandbox code `123456` to Demo Mode new sign-ups and `DEMO_ACCOUNTS` only.
- Preserved login access for legacy unverified accounts (`Member (unverified)`) with an in-profile OTP upgrade flow setting `email_verified_at`.
- Hardened Google Sign-In UX: secondary `"Google (browser only)"` notice + `"Open in browser"` link inside installed/embedded modes (`?app=1` / `st.context.is_embedded`) without blocking email/password, OTP, or Guest sign-in; friendly fallback when `st.login` or OAuth secrets are absent.

### Storage, PWA & Performance
- Added optional Supabase PostgREST persistence (`modules/storage.py`, `sql/supabase_schema.sql`, `scripts/migrate_json_to_supabase.py`) with RLS enabled (zero public policies) and automatic fail-soft fallback to local JSON storage.
- Added 90-second background `no-cors` server wake-up retry loop with `prefers-reduced-motion` progress animation in `pwa/index.html` and early pre-warm in `index.html`.
- Replaced CSS-blocking Google Fonts `@import` with non-blocking `st.html` links (`display=swap`), reserved mobile login/hero container heights (`components/theme.py`), and deferred heavy ML/NLP view imports inside `app.py`.

### Cleanup, Verification & Submission Docs
- Removed unused `run_nlp` and `last_error` variables flagged by `ruff check --select F821,F811,F841 .`.
- Removed unused `.devcontainer/devcontainer.json` and trimmed tracked `docs/screenshots/` to 8 compressed representative screenshots while retaining the full 3-viewport audit table (`docs/VISUAL_AUDIT.md`).
- Synchronized `README.md`, `DEPLOY.md`, and all submission docs (`PROJECT_REPORT.md`, `DEMO_RUNBOOK.md`, `DEMO_SCRIPT.md`, `PRESENTATION_OUTLINE.md`, `RELEASE_NOTES_v1.0.0.md`, `VIVA_QA.md`, `FINAL_CHECKLIST.md`) with `results/*.json` and verified test counts (`284` tests across `46` modules).

> Release tag command (ready to run after manual live verification):
> `git tag -a v1.0.0 -m "ReviewLens v1.0.0 submission"`
