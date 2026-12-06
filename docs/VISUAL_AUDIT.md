# ReviewLens Live Visual & Accessibility Audit (`1440x900`, `768x1024`, `390x844`)

Audit executed against the live running Streamlit application (`http://localhost:8501`) via Headless Chrome (`158.0.8127.36`) and Chrome DevTools Protocol (`puppeteer-core`). All 18 views x 3 widths (`1440x900`, `768x1024`, `390x844`) plus logged-out and `?embed=true&app=1` modes were audited (`58` renders verified in final sweep); 8 compressed representative screenshots are kept in `docs/screenshots/` (`1440/logged_out.png`, `1440/home.png`, `1440/live_analyzer.png`, `1440/product_comparison.png`, `1440/model_evaluation.png`, `1440/review_intelligence.png`, `390/logged_out.png`, `390/home.png`) alongside the full audit table below.

## Verification Summary (After Fixes)

- **Console errors / runtime JS exceptions**: `0` script/JS exceptions across all 58 audited renders (`0` horizontal overflow across `1440px`, `768px`, `390px`, `0` tracebacks, `0` raw HTML leakage). *(During rapid `< 1 s` scripted view switching at `768px`, Streamlit's ephemeral `/media/` session cache logged 4 transient 404 prefetches for previously rendered CSV/PNG download/image handles after leaving those views; normal interactive browsing at `1440px` and `390px` logged `0` errors.)*
- **Horizontal overflow (`scrollWidth > innerWidth`)**: `0px` across all 54 `(view, width)` combinations (`1440x900`, `768x1024`, `390x844`).
- **Top bar layout (`390px` mobile & `768px` tablet)**: `0` overlapping, clipped, or truncated top-bar controls; `Home` / `Product Comparison` / `Live Review Analyzer` crumbs keep `flex: 1; min-width: 0` cleanly beside search icon, compare pill, and `40px` circular avatar.
- **Raw HTML leakage**: `0` raw HTML blocks rendered as text/code across all views.
- **`?embed=true&app=1` vs normal browser mode (`390x844`)**:
  - With `?embed=true&app=1`: `"Install app"`, `"Download APK"`, `"Open installable"`, and `"Open in browser"` prompts are all hidden (`false`).
  - Without `app=1`: `"Install app"` is rendered (`true`).

---

## Audit Findings Table (`view | width | problem | fixed`)

| View | Width | Problem Observed | Fixed | Notes / Location |
| :--- | :--- | :--- | :--- | :--- |
| Logged-out (`logged_out`) | `390px` | Top-bar `Download app` primary pill rendered at `34px` height (`< 40px` mobile tap target) | Yes | Bumped to `40px` (`min-height: 40px`) in `components/theme.py` |
| Logged-out (`logged_out`) | `390px` | Progressive WebSocket hydration + `column-reverse` mobile layout caused CLS (`0 -> 1.4`) across cold Lighthouse runs | No | Documented in `docs/KNOWN_ISSUES.md` (Streamlit streaming hydration) |
| Logged-out (`logged_out`), Authenticated views | All | Primary buttons used `--accent` (`#9B5CFF`) behind white text (`3.58:1` contrast `< 4.5:1` WCAG AA) | Yes | Switched primary button fill to existing `THEME_TOKENS["--accent-2"]` (`#7138F5`, `5.86:1` with `#FFFFFF`) in `components/theme.py` |
| Home (`home`), Categories (`smartphones`, `laptops`, `headphones`, `cameras`, `all_products`) | All | Product card `<img src="data:...">` lacked explicit HTML `width` and `height` attributes (`unsized-images` Lighthouse warning) | Yes | Added `width="280" height="156"` with responsive CSS in `components/product_card.py` |
| Home (`home`), Categories, Sidebar | All | Custom UI badges/kickers (`rl-page-kicker`, `rl-kpi-label`, `rl-chip`, `metric-label`, `topic-pill`, `mono-badge`, `rl-sb-sub`, `sidebar-section-label`, product card `% OFF` / category / `Demo` chips, `.rl-tb-tray-pill`) rendered at `10.4px–11.5px` (`< 12px`) | Yes | Bumped custom font sizes to `>= 12px` (`0.75rem` / `12px`) in `components/theme.py` and `components/product_card.py` |
| Home (`home`), `install_app`, `product_details` | `390px` | Compare tray pill (`36px`), `stLinkButton` links (`36px`), `stSelectbox` (`34px`), and product-card `.rl-ext-link` (`15px`) were below `40px` tap height on mobile | Yes | Added `@media (max-width: 480px)` `min-height: 40px` for tray pill, `stLinkButton`, `baseweb select`, and `.rl-ext-link` in `components/theme.py` |
| Product Comparison (`product_comparison`) | `1440px`, `768px`, `390px` | `_BEAM_SEL` (`[data-testid="stVerticalBlock"]:has(>.stElementContainer .rl-beam)`) matched the entire page's outer `stVerticalBlock` container instead of only the login card and Best Pick verdict card | Yes | Scoped ancestor `:has(...)` in `_BEAM_SEL` to `.rl-auth-card-marker.rl-beam` (`components/theme.py` + `tests/test_theme.py`) |
| Model Evaluation (`model_evaluation`) | `390px` | Glide `st.dataframe` tables (`Evaluated Datasets`, `Summary Metrics`) clip rightmost columns horizontally at `390px` unless touch-panned | No | Documented in `docs/KNOWN_ISSUES.md` (`st.dataframe` canvas supports horizontal swipe) |
| Multiple views (`live_analyzer`, `review_intelligence`, `recommendations`, `saved_analyses`, `data_ingestion`, `methodology`) | `390px` | External text footer/inline anchors without `.rl-ext-link` (`GitHub Repository ↗`, `Search on Amazon India ↗`), Plotly modebar icons (`24x22`), `stDataFrame` toolbar icons (`24x24`), and Streamlit built-in `Main menu` / `Deploy` / `?` help icons (`15–25px`) are `< 40px` | No | Built-in Streamlit / Plotly toolbar controls & inline prose links; documented in `docs/KNOWN_ISSUES.md` |
| Offline / Restricted Network (`home`) | All | Google Fonts CSS (`fonts.googleapis.com`) logs `net::ERR_NAME_NOT_RESOLVED` when offline; UI falls back gracefully to system sans/monospace | No | Documented in `docs/KNOWN_ISSUES.md` (`Inter`/`Segoe UI`/`Roboto` fallback already defined) |
