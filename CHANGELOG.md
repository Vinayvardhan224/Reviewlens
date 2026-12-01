# Changelog

All notable changes for the final submission readiness pass of ReviewLens.

## [1.0.0] - 2026-12-01 (Final Submission Pass)

### Phase 1 — Bug Sweep & Verification
- **API Validation (`api.py`)**: Rejected non-numeric rating values in `/api/v1/upload-csv` with HTTP `400`.
- **NLP Preprocessing & Sentiment (`reviewlens/preprocessing/cleaner.py`, `modules/preprocessing.py`, `reviewlens/sentiment/vader_analyzer.py`)**: Normalized Unicode curly apostrophes (`\u2019`, `\u2018`, `\u02bc` -> `'`) prior to contraction expansion and VADER sentiment scoring so contractions like `"won’t"` and `"didn’t"` negate accurately.
- **Aspect & Comparison Guardrails (`modules/aspect_analysis.py`, `modules/recommendation.py`, `modules/review_summary.py`)**:
  - Prevented `"price drops"` / `"fps drops"` phrases from falsely matching the `Connectivity` aspect.
  - Enforced unique quote attribution across aspects so no review sentence is duplicated under two aspect headings.
  - Enforced the `>= 3` mentions rule inside `generate_category_recommendations` (matching comparison rules) so sparse aspects never win category awards.
  - Fixed signed NSS formatting (`:+.1f` / `:+.0f`) so negative scores never render malformed `"+-"` strings.
- **UI & Chart Keys (`app.py`, `components/comparison_view.py`, `components/install_page.py`, `scripts/verify_pwa.py`)**:
  - Added unique widget `key=` attributes to `st.plotly_chart` calls in Review Intelligence to eliminate `StreamlitDuplicateElementId` crashes on 0-review products / empty review datasets.
  - Removed 3 unused local variables flagged by `ruff` (`F841`).
- **Automated Regression Tests (`tests/test_all_views_smoke.py`, `tests/test_nlp_regressions.py`)**:
  - Verified all 18 Streamlit views across both guest and signed-in sessions via `AppTest`, 2/3/mixed comparison, single login form, and missing/empty dataset error handling.
  - Verified clean virtual environment install strictly from `requirements.txt` (`223` tests passing), startup/cached timings, WCAG AA contrast (`>= 4.63:1`), and statement line coverage (`docs/QUALITY_NOTES.md`, `docs/KNOWN_ISSUES.md`).

### Phase 2 — Repository Cleanup & Documentation Sync
- Removed unused leftovers (`legacy_landing.html`, `open_mobile_emulator.bat`, `share_assets/logo-full-transparent.png`, `share_assets/reviewlens_app_logo.png`), cleared local `__pycache__`, and updated `.gitignore` for `*.tmp`, `*.keystore`, `*.jks`, and Android build outputs.
- Created `scripts/update_readme_results.py` to generate README benchmark tables directly from `results/*.json` and compute live unit-test counts.
- Updated `README.md` and `app.py` Methodology view with **About / Privacy** disclosures, comprehensive **Known Limitations**, and **Troubleshooting**.
- Created `docs/README.md` documentation index.

### Phase 3 — Academic Report, Demo & Viva Suite
- Completed full report draft `docs/PROJECT_REPORT.md` backed by `results/model_comparison.json`, `results/fake_review_metrics.json`, `modules/evaluation.py`, and 10 real examples from `results/error_analysis.csv`.
- Updated `docs/DEMO_SCRIPT.md` with 3-minute and 5-minute scripts, per-step fallbacks, and pre-demo checklist.
- Extended `docs/VIVA_QA.md` to 40 verified Q&A entries matching real code and metrics.
- Added 10-slide presentation outline with speaker notes in `docs/PRESENTATION_OUTLINE.md`.

### Phase 4 — Release Readiness
- Expanded `scripts/check_deployment.py` to verify README test count parity, zero placeholder/TODO/FIXME strings in user-visible code, and zero broken docs links.
- Added `RELEASE_CHECKLIST.md`, `CHANGELOG.md`, and `docs/RELEASE_NOTES_v1.0.0.md`.
