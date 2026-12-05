# ReviewLens Known Issues & Operational Notes

These items were identified during the final verification pass and intentionally left unchanged or scoped out under freeze rules (`> 30` lines / cross-cutting refactor / runtime environment constraint):

1. **Streamlit `use_container_width` Deprecation Warnings**
   - *Details*: Existing Streamlit widgets across `app.py` and `components/` pass `use_container_width=True`, which logs a deprecation notice on Streamlit >= 1.42 (`"Please replace use_container_width with width"`).
   - *Reproduction*: Run `python -m unittest tests/test_all_views_smoke.py` and inspect stdout warnings.
   - *Impact*: Cosmetic warning only; rendering works identically across views. Replacing every instance touches > 30 lines across multiple modules, so deferred until post-submission.

2. **Google OAuth Inside Embedded Android WebView / Capacitor APK**
   - *Details*: Google's OAuth 2.0 policy blocks authentication requests originating inside embedded WebViews (`disallowed_useragent`).
   - *Workaround*: Use Email/Password, Guest mode, or install the PWA via Chrome / Safari instead of the APK wrapper when testing Google Sign-In.

3. **Ephemeral Account Storage on Streamlit Community Cloud**
   - *Details*: Registered accounts are saved locally in `data/users.json` (git-ignored). When Streamlit Community Cloud recycles or restarts a container, newly created user accounts revert unless backed by an external database.
   - *Workaround*: Documented visibly in the UI System Status & About/Privacy notices; use Demo Mode (`demo@reviewlens.com`) or Guest access after container reboots.

4. **Docker Build Not Executed Locally**
   - *Details*: `docker info` failed because the Docker Desktop daemon (`dockerDesktopLinuxEngine`) was stopped during the final pass.
   - *Reproduction*: Run `docker build -t reviewlens .` with Docker Desktop running.

5. **Real Browser / Physical Phone Checks**
   - *Details*: Post-freeze live Streamlit Cloud deployment, GitHub Pages PWA installation, and physical Android APK sideloading require manual testing after pushing (see `RELEASE_CHECKLIST.md`).

6. **Mobile `st.dataframe` Horizontal Table Clipping (`390px`)**
   - *Details*: Multi-column `st.dataframe` tables on `📈 Model Evaluation & Benchmarks` (`Evaluated Datasets`, `Summary Metrics`) clip rightmost columns visually at `390px` viewport width; Glide Data Grid still supports horizontal touch panning.
   - *Impact*: Scoped out under `< 30` lines / no redesign rule; consider responsive stacked summary cards or narrower column configs post-submission.

7. **Built-In Streamlit / Plotly Toolbar Tap Sizes & WebSocket Hydration Latency (`390px`)**
   - *Details*: Native Streamlit chrome controls (`Main menu`, `Deploy`, widget `?` help icons, `st.dataframe` toolbar icons, and Plotly modebar icons `24x22`) remain under `40x40px`.
   - *What remains slow and why (Streamlit WebSocket hydration)*: Even after removing render-blocking font `@import` rules (`components/theme.py`), reserving auth-card space (`min-height`), and lazy-loading heavy ML/NLP view modules (`app.py`), simulated mobile **LCP (`19.7 s`)**, **TTI (`19.7 s`)**, and remaining cold-load **CLS (`1.242`)** stay high. This is an architectural limit of **Streamlit's client hydration model**: the browser must download, parse, and execute Streamlit's React/TypeScript SPA bundle (`mainthread-work-breakdown`), open a Tornado WebSocket connection (`/_stcore/stream`), wait for the Python session script to initialize, and mount streamed `stVerticalBlock` / `stHorizontalBlock` delta trees progressively after first paint. Eliminating that remaining ~19 s cold LCP/TTI or framework CLS would require migrating the landing/login shell off Streamlit into static HTML/JS (out of scope under the no-redesign constraint).
