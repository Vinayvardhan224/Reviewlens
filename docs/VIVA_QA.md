# ReviewLens: 40 Viva Defense Questions & Honest Answers

Every answer below matches the actual implemented codebase, datasets, and observed metrics in ReviewLens.

---

### Core NLP & Sentiment Scoring

1. **Why did you use VADER instead of running a transformer like BERT in the live Streamlit app?**  
   VADER runs in under a millisecond on CPU with zero GPU or heavy memory footprint (fitting easily inside free-tier Streamlit Cloud RAM) while keeping every lexical valence and negation weight inspectable for explainability.

2. **What is the Net Sentiment Score (NSS) formula, and what happens when mentions are zero?**  
   $\text{NSS} = \frac{\text{pos\_count} - \text{neg\_count}}{\text{total\_count}} \times 100$ (`modules/sentiment.py`), ranging from `-100` to `+100`. When an aspect has zero mentions, ReviewLens sets `net_sentiment_score = None` (`"Insufficient review data"`) rather than `0.0` so buyers never confuse missing evidence with neutral feedback.

3. **How do you calculate Estimated CSAT and the Composite Decision Score?**  
   CSAT is $(\text{pos\_count} / \text{total\_count}) \times 100$. The composite score weights normalized star rating (`30%`), normalized NSS `(NSS + 100) / 2` (`45%`), and CSAT (`25%`).

4. **Why is VADER's Neutral F1 so low (`0.0000`) on the Amazon Electronics test split?**  
   VADER classifies neutral only inside the narrow `[-0.05, +0.05]` compound deadband (`results/model_comparison.json`). Real 3-star product reviews mix praise and complaints in the same text, pushing compound scores outside that tight deadband.

5. **Why did VADER achieve slightly higher raw test accuracy (`75.33%`) than TF-IDF + Logistic Regression (`73.33%`), while Logistic Regression won Macro F1 (`0.4578` vs `0.4323`)?**  
   Accuracy is dominated by the majority positive class (115/150 test samples). Because Logistic Regression uses `class_weight="balanced"`, it predicts minority negative/neutral classes more aggressively—raising Macro F1 and Negative F1 (`0.4390` vs `0.4167`) at a small cost to overall accuracy.

6. **How did you fix phrases like `"no lag"` or curly apostrophes (`"won’t"`, `"didn’t"`)?**  
   We added domain collocations like `"no lag": 2.6` to `DOMAIN_SENTIMENT_LEXICON` (`reviewlens/config.py`) and normalized Unicode curly quotes (`\u2019`, `\u2018`, `\u02bc` -> `'`) before contraction expansion and VADER scoring.

7. **How does ReviewLens handle mixed sentences like *"The battery is great, but the camera is terrible"*?**  
   `split_into_aspect_clauses` (`modules/preprocessing.py` and `reviewlens/absa/aspect_extractor.py`) splits sentences on contrastive conjunctions (`but`, `however`, `although`, `whereas`, `though`, `yet`) so each sub-clause is scored independently per aspect.

8. **What prevents one review sentence from cluttering multiple aspect quote lists?**  
   `analyze_reviews_aspects` maintains a per-product `used_quotes` set (case-normalized) so any sentence or clause is attributed as a representative quote to at most one aspect.

---

### Aspect Extraction, Topic Modeling & Evaluation

9. **How does category-specific ABSA differ between `modules/aspect_analysis.py` and `reviewlens/absa/`?**  
   `modules/aspect_analysis.py` provides fast hardware taxonomies tailored per storefront category (*Smartphones, Laptops, Headphones, Cameras*) with guards like ignoring `"price drops"` from `"Connectivity"`, while `reviewlens/absa/` adds spaCy syntactic dependency parsing (`en_core_web_sm`) for open aspect discovery in the standalone pipeline and SemEval benchmark.

10. **What if spaCy (`en_core_web_sm`) is unavailable at runtime?**  
    `reviewlens/absa/spacy_aspect_extractor.py` and the Methodology status panel fall back seamlessly to regex/keyword taxonomy matching without crashing the app.

11. **Why were SemEval-2014 Task 4 results `84.1%` recall and `54.5%` precision (`66.1%` F1)?**  
    Unsupervised syntactic noun-chunk parsing captures nearly all product attributes (`84.1%` recall on 100 Laptop sentences) without overfitting, while also extracting generic nouns like `"product"` or `"unit"`, lowering precision to `54.5%`.

12. **Why did you evaluate on Stanford SST-2, and why is it only a sanity check for ReviewLens?**  
    SST-2 (`872` dev sentences) provides a standard public GLUE reference benchmark where TF-IDF + LogReg trained on 67k SST-2 sentences reaches `81.31%` accuracy (`0.812` F1) vs VADER's `55.62%` exact / `67.55%` polarized accuracy. However, SST-2 contains single movie-review sentences rather than multi-aspect electronics reviews.

13. **Why is DistilBERT marked `[Published Reference Value]` (`91.3%`) instead of run live?**  
    Installing PyTorch + HuggingFace Transformers exceeds lightweight free-tier deployment memory budgets. Rather than omitting deep learning baselines or faking execution, we display HuggingFace/GLUE's official `distilbert-base-uncased-finetuned-sst-2-english` score (`91.3%` acc, `0.912` F1) with an explicit reference disclosure.

14. **Why use Latent Dirichlet Allocation (LDA) for topics, and how do you handle small review counts?**  
    LDA discovers latent keyword themes without pre-labelled categories using interactive slider control (`k = 2..6`). If fewer than 4 usable reviews exist (`extract_topic_clusters_result`), it returns a structured `"insufficient_text"` notice rather than failing or fabricating clusters.

15. **How does Extractive Review Q&A answer questions without an external LLM?**  
    `modules/review_qa.py` vectorizes the user question and review sentences using TF-IDF (`1-2` n-grams) and ranks sentences by cosine similarity, returning grounded review IDs, similarity scores, and sentiment polarity consensus—with zero third-party LLM API calls.

---

### Product Comparison & Recommendations

16. **How does the Product Comparison engine pick a winner, and what does `"Too close to call"` mean?**  
    `compare_products` (`modules/comparison.py`) compares composite scores (30% rating, 45% normalized NSS, 25% CSAT). It returns `"Too close to call"` whenever: (a) any compared product has `< 10` reviews, (b) sample sizes are imbalanced `>= 4:1` with `< 30` minimum reviews, or (c) top composite scores fall within `5.0` points (unless one product is `>= 15%` cheaper).

17. **Why do aspects with fewer than 3 mentions never win comparison wins or recommendation awards?**  
    Single-mention wins (1 out of 1 review) create misleading `100%` scores from anecdotal noise. Both `compare_products` (`modules/comparison.py`) and `generate_category_recommendations` (`modules/recommendation.py`) require `mentions >= 3` before assigning an aspect win or category award.

18. **Why do you block cross-category comparisons (e.g., comparing a Laptop vs a Smartphone)?**  
    Laptops evaluate *Processor/Keyboard/Cooling* while Smartphones evaluate *Camera/Display/Battery*. Comparing aspect NSS across mismatched taxonomies produces meaningless results, so cross-category selections trigger a refusal warning.

19. **How do you compare numeric specifications like price vs RAM/battery?**  
    `is_objective_higher_better` (`modules/comparison.py`) treats Price/Weight as lower-is-better and Battery/RAM/Storage/Refresh-Rate/Megapixels as higher-is-better, filtering out identical rows unless "Show all specs" is toggled.

20. **What are the top real linguistic failure modes from `results/error_analysis.csv`?**  
    Mixed 3-star boundary reviews (`boundary_neutral`), multi-word negation/litotes (`negation`), past-tense praise overriding later failures (`lexical_ambiguity`), misspellings like `"disapppointed"`, missing spaces after periods breaking tokenization, and sarcastic praise paired with defect details.

---

### Spam Detection & Integrity

21. **How does your Spam Detector work, and why didn't you rely solely on heuristics?**  
    `SpamDetector` merges rule-based signals (all-caps shouting, promotional triggers like WhatsApp/free gifts, external URLs, repeated templates, character loops) with a 9.6 MB supervised ExtraTrees (`n=200`) model trained on TF-IDF (`1-3` n-grams).

22. **What is the domain-shift caveat of your spam model?**  
    Our ExtraTrees classifier was trained on the Ott et al. (ACL 2011) corpus of 1,600 hotel reviews (`90.42%` accuracy, `90.69%` F1 on hotel held-out tests). Electronics hardware vocabulary differs from hotel amenities, so domain shift can cause false positives on concise shipping/packaging praise.

23. **Why doesn't a rating-sentiment mismatch (e.g., 5 stars + negative text) automatically flag a review as spam?**  
    Buyers frequently click the wrong star or express sarcasm/nitpicks in positive ratings. `SpamDetector` decouples `has_mismatch=True` as a separate data-quality indicator without falsely labeling genuine customers as spammers.

24. **How do you detect review bombing in custom CSV uploads?**  
    `detect_review_bursts` scans timestamp spikes within sliding windows, while `detect_near_duplicates` measures pairwise TF-IDF cosine similarity across distinct review IDs (`modules/csv_analyzer.py`).

25. **Why does `/api/v1/upload-csv` return HTTP 400 on non-numeric ratings or invalid extensions?**  
    Strict pre-pipeline validation (`api.py`) rejects non-`.csv` files, empty/oversized payloads (`> 15 MB`), missing text columns, out-of-range (`<1` or `>5`) ratings, and non-numeric ratings with explicit HTTP `400` errors before running inference.

---

### Security, Authentication & State

26. **Why did you use PBKDF2-HMAC-SHA256 with 600,000 iterations?**  
    600,000 iterations with a random 16-byte salt matches OWASP Password Storage guidelines for SHA-256, making offline rainbow-table and brute-force attacks computationally expensive while remaining native to Python's `hashlib` with zero extra C dependencies.

27. **How is OTP verification secured against brute-force and timing attacks?**  
    Codes are generated via `secrets.randbelow`, stored solely as salted SHA-256 hashes (verified with constant-time `hmac.compare_digest`), expire in 5 minutes, allow at most 3 verification attempts, and enforce a 60s resend cooldown plus 5 sends/hour/user and 100 sends/day caps persisted to JSON.

28. **How does Demo Mode avoid becoming a backdoor for real users?**  
    The mock OTP bypass (`123456`) only activates when `REVIEWLENS_DEMO_MODE=1` AND strictly for `DEMO_ACCOUNTS` (`demo@reviewlens.com`, etc.) or brand-new account signups—password resets on real existing user accounts are explicitly blocked (`tests/test_demo_safety.py`).

29. **How do lockouts persist if a user clears cookies or refreshes the page?**  
    Failed login counts and 10-minute lockout timestamps are stored disk-side keyed by SHA-256 identifier hashes in `data/auth_lockouts.json` (`modules/otp_manager.py`), independent of Streamlit `session_state`.

30. **How do you prevent race-condition corruption on `data/users.json`?**  
    `_save_user_db` (`modules/auth.py`) writes to a temporary file in the same directory under a `threading.Lock`, calls `os.fsync()`, and swaps atomically via `os.replace()`.

31. **What sensitive data is written to `logs/auth_events.jsonl`?**  
    None in plaintext: `modules/audit_logger.py` hashes email/phone identifiers with 16-character SHA-256 digests and never logs passwords, OTP codes, or API keys.

32. **Why does the authentication check run at the top of `app.py` before loading CSVs?**  
    Streamlit reruns top-to-bottom on every user interaction. Placing `render_auth_interface()` and `st.stop()` above catalogue reads eliminates wasted memory/CPU and prevents UI flashing before login.

---

### Architecture, PWA, Android APK & Operations

33. **How does the opening intro animation (`components/intro.py`) avoid blocking clicks or hurting accessibility?**  
    It uses pure CSS (`< 6 KB`, zero `<script>` tags) marked `aria-hidden="true"` and `role="presentation"`, shows once per session via `st.session_state["intro_done"]`, disables itself under `rl_reduce_effects` or `@media (prefers-reduced-motion: reduce)`, and ends with `pointer-events: none; visibility: hidden; display: none`.

34. **What are the PWA and Android APK really doing, and what are their limits?**  
    The PWA (`pwa/` on GitHub Pages) wraps the live Streamlit Cloud app inside an iframe with a cached service worker offline screen (`pwa/offline.html`). The Capacitor Android APK (`android/`) wraps the same live web app, so both require active internet connectivity for live NLP processing.

35. **Why does Google Sign-In behave differently inside the installed Android APK or PWA iframe?**  
    Google OAuth 2.0 rejects embedded WebViews and iframes (`disallowed_useragent`). Inside the installed app or embed frame, ReviewLens keeps email/password, OTP, and Guest access front and center with a calm secondary **"Google (browser only)"** link to open the browser version.

36. **How do newly registered accounts and saved analyses persist across Streamlit Community Cloud restarts?**  
    When `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` are configured in secrets, `modules/storage.py` stores users and saved summaries in RLS-protected Supabase PostgreSQL via PostgREST. When unconfigured or unreachable, it falls back cleanly to local JSON files (`data/users.json`, `data/saved_analyses.json`), which reset on free-tier container restarts.

37. **How is FastAPI protected against denial-of-service abuse?**  
    `api.py` enforces a 15 MB request body limit middleware, a 100-item batch cap, constant-time API-key verification (`secrets.compare_digest`), and a thread-safe amortized $O(1)$ IP sliding-window rate limiter (60 req/min).

38. **How do you ensure documentation metrics stay synchronized with real test and benchmark results?**  
    `scripts/update_readme_results.py` reads `results/*.json`, executes evaluation helpers, discovers unit tests via `unittest`, and updates `README.md` marker blocks programmatically; `scripts/check_deployment.py` enforces alignment before release.

39. **How fast are cold loads vs subsequent page transitions?**  
    Measured via `AppTest`, unauthenticated first boot takes ~9.1 s (Python/NLP imports + `@st.cache_resource` NLTK check), first authenticated data load takes ~0.95 s, and cached page switches take ~1.47 s via `@st.cache_data` keyed on file modification times.

40. **If you had 3 more months, what would you improve first?**  
    (1) Scale the optional Supabase storage layer into multi-worker server deployment on a persistent VPS, (2) unify `modules/` and `reviewlens/` into a single shared NLP layer, (3) fine-tune a small multilingual model supporting Indian code-mixed reviews (e.g. Hinglish), and (4) train a dedicated e-commerce spam dataset to remove the hotel-domain shift.

41. **Why does Saved Analyses store only compact summaries and up to 3 quotes per side instead of full uploaded CSV/Excel dumps?**  
    Saving only metadata (`id`, `title`, timestamp, source), aggregate counts, NSS, the aspect table, and at most 3 short positive/negative evidence quotes caps disk usage cleanly for a 50-item-per-user JSON store (`data/saved_analyses.json`), avoids persisting third-party raw customer text unnecessarily, and keeps load/compare/PDF generation near-instantaneous.

42. **What happens when non-English reviews are entered or uploaded?**  
    `modules/language_check.py` checks Unicode script ratios (Devanagari, Arabic, CJK, etc.) and English vs Romanised Hindi/Spanish stop-word ratios using standard-library Python only. Live Analyzer displays a reliability warning (`"This looks non-English..."`), while batch CSV/Excel uploads report how many rows were flagged and exclude them from headline KPIs and aspect metrics by default unless the user ticks `"Include them anyway"`.

43. **How do you summarize each reported evaluation metric in one honest sentence?**  
    - **Accuracy**: Total correct labels on the held-out split (`75.33%` VADER / `73.33%` LogReg on UCSD Amazon), inflated slightly by the positive majority class.
    - **Precision**: Share of predicted positive/negative/spam labels that were genuinely right (`88.19%` spam precision on Ott et al.; `54.5%` aspect precision on SemEval due to generic nouns).
    - **Recall**: Share of actual true items recovered (`84.1%` aspect recall on SemEval Laptops; `93.33%` spam recall on Ott et al.).
    - **Macro F1**: Unweighted mean of Negative, Neutral, and Positive F1 (`0.4578` LogReg vs `0.4323` VADER), exposing weak neutral recall (`0.0000` VADER / `0.0833` LogReg) instead of hiding behind majority accuracy.
    - **Net Sentiment Score (NSS)**: Scaled balance `((pos - neg) / total) * 100` (`-100..+100`) backed by an `"Evidence"` clause drawer showing review IDs/dates and flagging `"Not enough reviews"` when `< 3` mentions exist.
