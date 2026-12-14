"""
FastAPI REST API Service for ReviewLens.
Exposes real-time NLP analysis endpoints and serves the modern frontend web UI.
"""

import sys
from pathlib import Path
from typing import List, Optional, Dict, Any, Deque
from collections import defaultdict, deque
import threading
import time
import os
import io
import secrets
import zipfile
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, UploadFile, File, Request, Security, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Ensure package is on sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from reviewlens.pipeline import ReviewLensPipeline
from reviewlens.models import ReviewAnalysis, BatchAnalysisResult
from reviewlens.config import DEFAULT_ASPECT_TAXONOMY
from reviewlens.v2_engine import (
    analyze_deep,
    ask_product_semantic,
    compare_v2_products,
    fetch_product_reviews_live,
    get_v2_overview,
    get_v2_product_detail,
    get_v2_workspace,
    list_v2_products,
    parse_raw_reviews_blob,
    save_v2_workspace,
    search_v2_corpus,
    synthesize_buy_verdict,
)
from reviewlens.v2_auth import (
    SESSION_COOKIE_NAME,
    get_auth_capabilities,
    issue_session_token,
    v2_complete_forgot_password,
    v2_complete_verify_existing,
    v2_google_auth_url,
    v2_google_callback,
    v2_google_exchange,
    v2_guest_session,
    v2_login,
    v2_start_forgot_password,
    v2_start_signup,
    v2_start_verify_existing,
    v2_verify_signup,
    verify_session_token,
)
import pandas as pd

app = FastAPI(
    title="ReviewLens API",
    description="NLP-Based Smart Product Review Analysis Microservice with Rate Limiting & Auth",
    version="2.0.0"
)

# Configurable origins for production security
ALLOWED_ORIGINS = os.getenv(
    "REVIEWLENS_ALLOWED_ORIGINS",
    "http://localhost:8501,http://127.0.0.1:8501,http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["*"],
)

# Request size limiter (15 MB maximum)
MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(15 * 1024 * 1024)))

@app.middleware("http")
async def request_size_limiter(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_CONTENT_LENGTH:
                return JSONResponse(
                    status_code=413,
                    content={"detail": f"Payload too large. Maximum allowed size is {MAX_CONTENT_LENGTH} bytes."}
                )
        except ValueError:
            pass
    elif request.method in ("POST", "PUT", "PATCH"):
        # Handle chunked transfer-encoding or missing content-length header
        body_parts = []
        bytes_received = 0
        async for chunk in request.stream():
            bytes_received += len(chunk)
            if bytes_received > MAX_CONTENT_LENGTH:
                return JSONResponse(
                    status_code=413,
                    content={"detail": f"Payload too large. Maximum allowed size is {MAX_CONTENT_LENGTH} bytes."}
                )
            body_parts.append(chunk)

        full_body = b"".join(body_parts)
        async def receive():
            return {"type": "http.request", "body": full_body, "more_body": False}
        request._receive = receive

    return await call_next(request)

# Rate limiting: 60 requests/minute per client IP
RATE_LIMIT_PER_MINUTE = int(os.getenv("REVIEWLENS_RATE_LIMIT", "60"))
_rate_limit_lock = threading.Lock()
_client_requests: Dict[str, Deque[float]] = defaultdict(deque)
_last_cleanup_time: float = 0.0
CLEANUP_INTERVAL_SECONDS: float = 60.0

def check_rate_limit(client_id: str, force_cleanup: bool = False) -> bool:
    """
    High-performance sliding-window rate limiter keyed on client IP address.
    Per-request operations are O(1) amortized queue trims on the calling client only.
    Periodic sweep of stale/inactive client entries runs at most once every 60 seconds
    to bound memory usage without degrading request latency under heavy traffic.
    """
    global _last_cleanup_time
    now = time.time()
    window = 60.0
    with _rate_limit_lock:
        # Periodic cleanup of inactive client keys (throttled to once per minute or when forced)
        if force_cleanup or (now - _last_cleanup_time >= CLEANUP_INTERVAL_SECONDS):
            stale_clients = [cid for cid, times in _client_requests.items() if not times or times[-1] < now - window]
            for cid in stale_clients:
                del _client_requests[cid]
            _last_cleanup_time = now

        req_times = _client_requests[client_id]
        while req_times and req_times[0] < now - window:
            req_times.popleft()
        if len(req_times) >= RATE_LIMIT_PER_MINUTE:
            return False
        req_times.append(now)
        return True

# API Key Authentication
API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)
CONFIGURED_API_KEY = os.getenv("REVIEWLENS_API_KEY", "")
REQUIRE_API_KEY = os.getenv("REVIEWLENS_REQUIRE_API_KEY", "false").lower() in ("true", "1", "yes")

async def verify_api_access(request: Request, api_key: Optional[str] = Security(API_KEY_HEADER)):
    """
    Validates API key (timing-attack resistant via secrets.compare_digest) and enforces
    sliding-window IP-based rate limiting. Rejects requests if key requirement is misconfigured.
    """
    configured_key = (os.getenv("REVIEWLENS_API_KEY", CONFIGURED_API_KEY) or "").strip()
    require_key = (os.getenv("REVIEWLENS_REQUIRE_API_KEY", "false").lower() in ("true", "1", "yes")) or REQUIRE_API_KEY

    # 1. API Key Validation
    if require_key or configured_key:
        if require_key and not configured_key:
            # If server is configured to require an API key but no key was set, reject all requests
            raise HTTPException(
                status_code=500,
                detail="Server configuration error: REVIEWLENS_REQUIRE_API_KEY is enabled, but no valid REVIEWLENS_API_KEY is configured."
            )

        auth_header = request.headers.get("Authorization", "")
        bearer_token = auth_header.replace("Bearer ", "").strip() if auth_header.startswith("Bearer ") else ""
        provided_key = (api_key or bearer_token or "").strip()

        if not provided_key or not secrets.compare_digest(provided_key, configured_key):
            raise HTTPException(
                status_code=401,
                detail="Invalid or missing API Key. Provide a valid 'X-API-Key' or 'Authorization: Bearer <key>' header.",
                headers={"WWW-Authenticate": "ApiKey"}
            )

    # 2. Rate Limiting keyed on verified client IP (unverified/random keys cannot bypass)
    client_ip = request.client.host if request.client else "unknown"
    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Maximum 60 requests per minute allowed.",
            headers={"Retry-After": "60"}
        )

    return True

pipeline = ReviewLensPipeline()


class SingleReviewRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=15000, example="The battery life is stellar and lasts 40 hours, but the earcups feel tight.")
    rating: Optional[float] = Field(None, ge=1.0, le=5.0, example=4.0)
    title: Optional[str] = Field(None, max_length=500, example="Great battery, uncomfortable fit")
    date: Optional[str] = Field(None, example="2026-03-15")
    verified_purchase: Optional[bool] = Field(None, example=True)


class BatchReviewRequest(BaseModel):
    reviews: List[SingleReviewRequest]


@app.get("/", response_class=HTMLResponse)
def serve_ui():
    """Serve the built React v2 SPA at root when present, falling back to legacy index.html."""
    v2_index = BASE_DIR / "frontend" / "dist" / "index.html"
    if v2_index.exists():
        return FileResponse(v2_index)
    html_file = BASE_DIR / "index.html"
    if html_file.exists():
        return FileResponse(html_file)
    return {
        "service": "ReviewLens NLP Intelligence Service",
        "status": "operational",
        "version": "2.0.0",
        "documentation": "/docs"
    }


FRONTEND_ASSETS = BASE_DIR / "frontend" / "dist" / "assets"
if FRONTEND_ASSETS.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_ASSETS)), name="v2_assets")


@app.get("/favicon.svg", include_in_schema=False)
@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    for candidate in (
        BASE_DIR / "frontend" / "dist" / "favicon.svg",
        BASE_DIR / "frontend" / "public" / "favicon.svg",
    ):
        if candidate.exists():
            return FileResponse(candidate, media_type="image/svg+xml")
    raise HTTPException(status_code=404, detail="Favicon not found")


@app.get("/manifest.webmanifest", include_in_schema=False)
def serve_v2_manifest():
    for candidate in (
        BASE_DIR / "frontend" / "dist" / "manifest.webmanifest",
        BASE_DIR / "frontend" / "public" / "manifest.webmanifest",
    ):
        if candidate.exists():
            return FileResponse(candidate, media_type="application/manifest+json")
    raise HTTPException(status_code=404, detail="Manifest not found")


@app.get("/sw.js", include_in_schema=False)
def serve_v2_sw():
    for candidate in (
        BASE_DIR / "frontend" / "dist" / "sw.js",
        BASE_DIR / "frontend" / "public" / "sw.js",
    ):
        if candidate.exists():
            return FileResponse(candidate, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="Service worker not found")


@app.get("/icons/{filename}", include_in_schema=False)
def serve_v2_icon(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid icon name")
    for base in (BASE_DIR / "frontend" / "dist" / "icons", BASE_DIR / "frontend" / "public" / "icons"):
        candidate = base / filename
        if candidate.exists():
            return FileResponse(candidate)
    raise HTTPException(status_code=404, detail="Icon not found")


@app.get("/about", response_class=HTMLResponse)
def serve_landing():
    """Serve the animated scrolling landing page that explains ReviewLens."""
    html_file = BASE_DIR / "landing.html"
    if html_file.exists():
        return FileResponse(html_file)
    raise HTTPException(status_code=404, detail="landing.html not found")


@app.get("/health")
@app.get("/api/v1/health")
def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "ReviewLens"}


@app.get("/api/v1/aspects")
def get_supported_aspects() -> Dict[str, List[str]]:
    """Retrieve all supported aspect categories and seed keywords."""
    return DEFAULT_ASPECT_TAXONOMY


@app.post("/api/v1/analyze", response_model=ReviewAnalysis, dependencies=[Depends(verify_api_access)])
def analyze_review(request: SingleReviewRequest):
    """
    Analyze a single review in real-time.
    Computes sentiment, spam score, dominant emotion, and aspect-based sentiments.
    """
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Review text cannot be empty.")

    result = pipeline.analyze_single(
        text=request.text,
        rating=request.rating,
        title=request.title,
        date=request.date,
        verified_purchase=request.verified_purchase
    )
    return result


MAX_BATCH_SIZE = 100


@app.post("/api/v1/analyze-batch", response_model=BatchAnalysisResult, dependencies=[Depends(verify_api_access)])
def analyze_batch(request: BatchReviewRequest):
    """
    Analyze a batch of reviews and generate executive KPIs, SWOT, and recommendations.
    Enforces maximum batch request limit of 100 items for DoS protection.
    """
    if not request.reviews:
        raise HTTPException(status_code=400, detail="Batch reviews list cannot be empty.")
    if len(request.reviews) > MAX_BATCH_SIZE:
        raise HTTPException(status_code=400, detail=f"Batch size exceeds maximum limit of {MAX_BATCH_SIZE} reviews per request.")

    dicts = [r.model_dump() for r in request.reviews]
    result = pipeline.analyze_dataset(dicts)
    return result


@app.post("/api/v1/upload-csv", response_model=BatchAnalysisResult, dependencies=[Depends(verify_api_access)])
async def upload_csv_and_analyze(
    file: UploadFile = File(...),
    text_column: str = "text",
    rating_column: Optional[str] = "rating"
):
    """
    Upload a CSV review dataset and receive complete business intelligence summary.
    Includes strict validation for file size, row count, schema, and column data types.
    """
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files (.csv) are supported via this endpoint.")

    contents = await file.read()

    # 1. Size validation (max 15 MB)
    MAX_SIZE = 15 * 1024 * 1024
    if len(contents) > MAX_SIZE:
        raise HTTPException(status_code=413, detail=f"File too large. Maximum allowed size is 15 MB (uploaded {len(contents) / (1024*1024):.1f} MB).")

    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is completely empty.")

    try:
        df = pd.read_csv(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse CSV format: {str(e)}")

    # 2. Row count validation
    if df.empty or len(df) == 0:
        raise HTTPException(status_code=400, detail="The uploaded CSV contains 0 rows of data.")
    if len(df) > 50000:
        raise HTTPException(status_code=400, detail=f"The uploaded CSV exceeds maximum limit of 50,000 rows (found {len(df)} rows).")

    # 3. Schema & column existence
    if text_column not in df.columns:
        raise HTTPException(
            status_code=400,
            detail=f"Required text column '{text_column}' not found. Available columns: {list(df.columns)}"
        )

    # 4. Check that text column is not all null
    valid_text_count = df[text_column].dropna().astype(str).str.strip().ne("").sum()
    if valid_text_count == 0:
        raise HTTPException(status_code=400, detail=f"Column '{text_column}' contains no readable review text.")

    # 5. Rating column validation
    if rating_column and rating_column in df.columns:
        raw_ratings = df[rating_column]
        num_ratings = pd.to_numeric(raw_ratings, errors="coerce")
        non_numeric = (raw_ratings.notna() & raw_ratings.astype(str).str.strip().ne("") & num_ratings.isna()).sum()
        if non_numeric > 0:
            raise HTTPException(status_code=400, detail=f"Rating column '{rating_column}' contains {non_numeric} non-numeric values.")
        out_of_bounds = ((num_ratings < 1.0) | (num_ratings > 5.0)).sum()
        if out_of_bounds > 0:
            raise HTTPException(status_code=400, detail=f"Rating column '{rating_column}' contains {out_of_bounds} values outside the valid 1.0-5.0 range.")

    result = pipeline.analyze_dataset(df, text_column=text_column, rating_column=rating_column)
    return result


# ==============================================================================
# ReviewLens v2 Deep NLP, Corpus Search, Clustering & Multi-Model Endpoints
# ==============================================================================


class DeepAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=15000)
    rating: Optional[float] = Field(None, ge=1.0, le=5.0)
    category: str = Field("Smartphones", max_length=64)
    disabled_indices: List[int] = Field(default_factory=list)


class CompareProductsRequest(BaseModel):
    product_ids: List[str] = Field(..., min_length=2, max_length=3)


@app.get("/api/v2/overview")
def v2_overview():
    return get_v2_overview()


@app.post("/api/v2/analyze-deep", dependencies=[Depends(verify_api_access)])
def v2_analyze_deep(req: DeepAnalyzeRequest):
    try:
        return analyze_deep(
            text=req.text,
            rating=req.rating,
            category=req.category,
            disabled_indices=req.disabled_indices,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/v2/products")
def v2_products(category: Optional[str] = None, search: str = "", sort_by: str = "reviews"):
    try:
        return {"items": list_v2_products(category=category, search=search, sort_by=sort_by)}
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/v2/products/{product_id}")
def v2_product_detail(product_id: str):
    try:
        detail = get_v2_product_detail(product_id)
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if not detail:
        raise HTTPException(status_code=404, detail="Product not found.")
    return detail


@app.get("/api/v2/corpus/search")
def v2_corpus_search(
    q: str = "",
    source: str = "all",
    rating: Optional[int] = None,
    fake_filter: str = "all",
    verified_only: bool = False,
    page: int = 1,
    page_size: int = 20,
):
    try:
        return search_v2_corpus(
            q=q,
            source=source,
            rating=rating,
            fake_filter=fake_filter,
            verified_only=verified_only,
            page=page,
            page_size=min(max(page_size, 5), 50),
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.post("/api/v2/compare")
def v2_compare(req: CompareProductsRequest):
    try:
        return compare_v2_products(req.product_ids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


class AskProductRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=300)


class V2LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=160)


class V2SignupRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=8, max_length=160)
    confirm_password: str = Field(..., min_length=8, max_length=160)


class V2VerifyOtpRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    code: str = Field(..., min_length=6, max_length=12)


class V2ForgotRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)


class V2ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    code: str = Field(..., min_length=6, max_length=12)
    new_password: str = Field(..., min_length=8, max_length=160)
    confirm_password: str = Field(..., min_length=8, max_length=160)


@app.post("/api/v2/products/{product_id}/ask")
def v2_ask_product(product_id: str, req: AskProductRequest):
    try:
        return ask_product_semantic(product_id=product_id, question=req.question)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


def _is_https_request(request: Request) -> bool:
    proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    return request.url.scheme == "https" or proto == "https"


def _auth_json_response(res: Dict[str, Any], request: Request) -> JSONResponse:
    resp = JSONResponse(content=res)
    if res.get("success") and isinstance(res.get("user"), dict):
        token = issue_session_token(res["user"])
        resp.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=token,
            httponly=True,
            samesite="lax",
            secure=_is_https_request(request),
            path="/",
            max_age=30 * 86400,
        )
    return resp


def _require_workspace_owner(request: Request, user_key: str) -> Dict[str, Any]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    sess = verify_session_token(token)
    if not sess:
        raise HTTPException(status_code=401, detail="Active session cookie required for synced workspace.")
    if sess.get("identifier", "").strip().lower() != (user_key or "").strip().lower():
        raise HTTPException(status_code=403, detail="Cannot access or modify another user's workspace.")
    return sess


@app.get("/api/v2/auth/status")
def v2_auth_status():
    return get_auth_capabilities()


@app.get("/api/v2/auth/me")
def v2_auth_me(request: Request):
    sess = verify_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    return {"authenticated": bool(sess), "user": sess}


@app.post("/api/v2/auth/logout")
def v2_auth_logout():
    resp = JSONResponse(content={"success": True})
    resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return resp


@app.post("/api/v2/auth/login")
def v2_auth_login(req: V2LoginRequest, request: Request):
    return _auth_json_response(v2_login(email=req.email, password=req.password), request)


@app.post("/api/v2/auth/register")
def v2_auth_register(req: V2SignupRequest):
    return v2_start_signup(
        name=req.name,
        email=req.email,
        password=req.password,
        confirm_password=req.confirm_password,
    )


@app.post("/api/v2/auth/verify-otp")
def v2_auth_verify(req: V2VerifyOtpRequest, request: Request):
    return _auth_json_response(v2_verify_signup(email=req.email, code=req.code), request)


@app.post("/api/v2/auth/guest")
def v2_auth_guest(request: Request):
    return _auth_json_response(v2_guest_session(), request)


@app.post("/api/v2/auth/forgot-password")
def v2_auth_forgot(req: V2ForgotRequest):
    return v2_start_forgot_password(email=req.email)


@app.post("/api/v2/auth/reset-password")
def v2_auth_reset(req: V2ResetPasswordRequest):
    return v2_complete_forgot_password(
        email=req.email,
        code=req.code,
        new_password=req.new_password,
        confirm_password=req.confirm_password,
    )


@app.post("/api/v2/auth/verify-existing/start")
def v2_auth_verify_existing_start(req: V2ForgotRequest):
    return v2_start_verify_existing(email=req.email)


@app.post("/api/v2/auth/verify-existing/confirm")
def v2_auth_verify_existing_confirm(req: V2VerifyOtpRequest, request: Request):
    return _auth_json_response(v2_complete_verify_existing(email=req.email, code=req.code), request)


class V2GoogleExchangeRequest(BaseModel):
    token: str = Field(..., min_length=8, max_length=256)


class VerdictRequest(BaseModel):
    dealbreakers: Optional[Dict[str, Any]] = None


class WorkspaceSyncRequest(BaseModel):
    user_key: str = Field(..., min_length=1, max_length=160)
    saved_items: List[Any] = Field(default_factory=list)
    shortlist: List[str] = Field(default_factory=list)
    dealbreakers: Dict[str, Any] = Field(default_factory=dict)


@app.get("/api/v2/auth/google/start")
def v2_auth_google_start(request: Request):
    cb_url = f"{str(request.base_url).rstrip('/')}/api/v2/auth/google/callback"
    url = v2_google_auth_url(cb_url)
    if not url:
        return RedirectResponse(f"/?{urlencode({'google_error': 'Google Sign-In is not configured on this server.'})}")
    return RedirectResponse(url)


@app.get("/api/v2/auth/google/callback")
def v2_auth_google_cb(request: Request, code: str = "", state: str = "", error: str = ""):
    if error:
        return RedirectResponse(f"/?{urlencode({'google_error': f'Google sign-in cancelled: {error}'})}")
    cb_url = f"{str(request.base_url).rstrip('/')}/api/v2/auth/google/callback"
    res = v2_google_callback(code=code, state=state, redirect_uri=cb_url)
    if not res.get("success"):
        return RedirectResponse(f"/?{urlencode({'google_error': res.get('message', 'Google sign-in failed.')})}")
    return RedirectResponse(f"/?{urlencode({'google_token': res['exchange_token']})}")


class ParseRawReviewsRequest(BaseModel):
    raw_text: str = Field(..., min_length=1, max_length=60000)


class FetchProductUrlRequest(BaseModel):
    url_or_asin: str = Field(..., min_length=5, max_length=500)
    domain: str = Field("com", max_length=12)
    max_reviews: int = Field(20, ge=5, le=40)


@app.post("/api/v2/auth/google/exchange")
def v2_auth_google_exchange_ep(req: V2GoogleExchangeRequest, request: Request):
    return _auth_json_response(v2_google_exchange(req.token), request)


@app.post("/api/v2/products/{product_id}/verdict")
def v2_product_verdict(product_id: str, req: Optional[VerdictRequest] = None):
    try:
        return synthesize_buy_verdict(product_id=product_id, dealbreakers=(req.dealbreakers if req else None))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/v2/workspace")
def v2_get_ws(user_key: str, request: Request):
    _require_workspace_owner(request, user_key)
    return get_v2_workspace(user_key=user_key)


@app.put("/api/v2/workspace")
def v2_put_ws(req: WorkspaceSyncRequest, request: Request):
    _require_workspace_owner(request, req.user_key)
    return save_v2_workspace(
        user_key=req.user_key,
        saved_items=req.saved_items,
        shortlist=req.shortlist,
        dealbreakers=req.dealbreakers,
    )


@app.post("/api/v2/parse-reviews", dependencies=[Depends(verify_api_access)])
def v2_parse_and_analyze_raw(req: ParseRawReviewsRequest):
    parsed = parse_raw_reviews_blob(req.raw_text)
    items = parsed["items"]
    if not items:
        raise HTTPException(status_code=400, detail="Could not extract readable reviews from pasted text.")
    batch_res = pipeline.analyze_dataset(items)
    return {
        "detected_format": parsed["detected_format"],
        "parsed_count": len(items),
        "items": items,
        "batch_result": batch_res.model_dump() if hasattr(batch_res, "model_dump") else batch_res,
    }


@app.post("/api/v2/fetch-product-reviews", dependencies=[Depends(verify_api_access)])
def v2_fetch_live_product_reviews(req: FetchProductUrlRequest):
    res = fetch_product_reviews_live(
        url_or_asin=req.url_or_asin,
        domain=req.domain,
        max_reviews=req.max_reviews,
    )
    if not res.get("success"):
        return res
    batch_res = pipeline.analyze_dataset(res["items"])
    return {
        "success": True,
        "asin": res.get("asin"),
        "parsed_count": len(res["items"]),
        "items": res["items"],
        "batch_result": batch_res.model_dump() if hasattr(batch_res, "model_dump") else batch_res,
    }


@app.get("/api/v2/extension.zip")
def v2_download_extension():
    ext_dir = BASE_DIR / "extension"
    if not ext_dir.is_dir():
        raise HTTPException(status_code=404, detail="Browser extension directory not found.")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(ext_dir.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, arcname=f"reviewlens-extension/{file_path.relative_to(ext_dir).as_posix()}")
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="reviewlens-extension.zip"'},
    )
