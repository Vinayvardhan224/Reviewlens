import type {
  AuthCapabilities,
  AuthUser,
  BatchAnalysisResult,
  CompareResponse,
  CorpusSearchResult,
  DealbreakerRules,
  DeepAnalyzeResponse,
  OverviewResponse,
  ProductDetail,
  ProductSummary,
  ProductVerdict,
  SemanticAskResponse,
  WorkspacePayload,
} from "./types";

async function reqJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { credentials: "include", ...init });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) msg = String(err.detail);
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export function fetchOverview(): Promise<OverviewResponse> {
  return reqJson("/api/v2/overview");
}

export function analyzeDeep(payload: {
  text: string;
  rating: number | null;
  category: string;
  disabled_indices: number[];
}): Promise<DeepAnalyzeResponse> {
  return reqJson("/api/v2/analyze-deep", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function fetchProducts(params: {
  category?: string;
  search?: string;
  sort_by?: string;
}): Promise<{ items: ProductSummary[] }> {
  const sp = new URLSearchParams();
  if (params.category) sp.set("category", params.category);
  if (params.search) sp.set("search", params.search);
  if (params.sort_by) sp.set("sort_by", params.sort_by);
  return reqJson(`/api/v2/products?${sp.toString()}`);
}

export function fetchProductDetail(productId: string): Promise<ProductDetail> {
  return reqJson(`/api/v2/products/${encodeURIComponent(productId)}`);
}

export function searchCorpus(params: {
  q?: string;
  source?: string;
  rating?: number | null;
  fake_filter?: string;
  verified_only?: boolean;
  page?: number;
  page_size?: number;
}): Promise<CorpusSearchResult> {
  const sp = new URLSearchParams();
  if (params.q) sp.set("q", params.q);
  if (params.source) sp.set("source", params.source);
  if (params.rating != null) sp.set("rating", String(params.rating));
  if (params.fake_filter) sp.set("fake_filter", params.fake_filter);
  if (params.verified_only) sp.set("verified_only", "true");
  sp.set("page", String(params.page ?? 1));
  sp.set("page_size", String(params.page_size ?? 20));
  return reqJson(`/api/v2/corpus/search?${sp.toString()}`);
}

export function compareProducts(productIds: string[]): Promise<CompareResponse> {
  return reqJson("/api/v2/compare", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ product_ids: productIds }),
  });
}

export function askProductSemantic(
  productId: string,
  question: string
): Promise<SemanticAskResponse> {
  return reqJson(`/api/v2/products/${encodeURIComponent(productId)}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
}

export function fetchAuthCapabilities(): Promise<AuthCapabilities> {
  return reqJson("/api/v2/auth/status");
}

export function loginWithEmail(payload: {
  email: string;
  password: string;
}): Promise<{ success: boolean; message: string; user?: AuthUser }> {
  return reqJson("/api/v2/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function registerWithEmailOtp(payload: {
  name: string;
  email: string;
  password: string;
  confirm_password: string;
}): Promise<{
  success: boolean;
  requires_verification?: boolean;
  masked_email?: string;
  cooldown_seconds?: number;
  demo_sandbox?: boolean;
  message: string;
}> {
  return reqJson("/api/v2/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function verifySignupOtp(payload: {
  email: string;
  code: string;
}): Promise<{ success: boolean; message: string; user?: AuthUser }> {
  return reqJson("/api/v2/auth/verify-otp", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function startGuestSession(): Promise<{ success: boolean; user: AuthUser }> {
  return reqJson("/api/v2/auth/guest", { method: "POST" });
}

export function requestPasswordReset(email: string): Promise<{
  success: boolean;
  masked_email?: string;
  cooldown_seconds?: number;
  message: string;
}> {
  return reqJson("/api/v2/auth/forgot-password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
}

export function completePasswordReset(payload: {
  email: string;
  code: string;
  new_password: string;
  confirm_password: string;
}): Promise<{ success: boolean; message: string }> {
  return reqJson("/api/v2/auth/reset-password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function startVerifyExistingEmail(email: string): Promise<{
  success: boolean;
  already_verified?: boolean;
  masked_email?: string;
  cooldown_seconds?: number;
  message: string;
  user?: AuthUser;
}> {
  return reqJson("/api/v2/auth/verify-existing/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
}

export function confirmVerifyExistingEmail(payload: {
  email: string;
  code: string;
}): Promise<{ success: boolean; message: string; user?: AuthUser }> {
  return reqJson("/api/v2/auth/verify-existing/confirm", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function analyzeBatchReviews(
  reviews: { text: string; rating?: number | null; title?: string | null }[]
): Promise<BatchAnalysisResult> {
  return reqJson("/api/v1/analyze-batch", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reviews }),
  });
}

export function uploadCsvReviews(
  file: File,
  textColumn = "text",
  ratingColumn = "rating"
): Promise<BatchAnalysisResult> {
  const form = new FormData();
  form.append("file", file);
  const sp = new URLSearchParams();
  sp.set("text_column", textColumn);
  if (ratingColumn.trim()) sp.set("rating_column", ratingColumn.trim());
  return reqJson(`/api/v1/upload-csv?${sp.toString()}`, {
    method: "POST",
    body: form,
  });
}

export function exchangeGoogleToken(
  token: string
): Promise<{ success: boolean; message?: string; user?: AuthUser }> {
  return reqJson("/api/v2/auth/google/exchange", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
}

export function fetchProductVerdict(
  productId: string,
  dealbreakers?: Partial<DealbreakerRules>
): Promise<ProductVerdict> {
  return reqJson(`/api/v2/products/${encodeURIComponent(productId)}/verdict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dealbreakers: dealbreakers ?? null }),
  });
}

export function fetchWorkspace(userKey: string): Promise<WorkspacePayload> {
  return reqJson(`/api/v2/workspace?user_key=${encodeURIComponent(userKey)}`);
}

export function saveWorkspace(payload: {
  user_key: string;
  saved_items: WorkspacePayload["saved_items"];
  shortlist: string[];
  dealbreakers: DealbreakerRules;
}): Promise<WorkspacePayload> {
  return reqJson("/api/v2/workspace", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function fetchAuthMe(): Promise<{ authenticated: boolean; user: AuthUser | null }> {
  return reqJson("/api/v2/auth/me");
}

export function logoutSession(): Promise<{ success: boolean }> {
  return reqJson("/api/v2/auth/logout", { method: "POST" });
}

export function parseRawReviews(raw_text: string): Promise<{
  detected_format: string;
  parsed_count: number;
  items: { text: string; rating?: number | null; title?: string | null }[];
  batch_result: BatchAnalysisResult;
}> {
  return reqJson("/api/v2/parse-reviews", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ raw_text }),
  });
}

export function fetchProductReviewsByLink(payload: {
  url_or_asin: string;
  domain?: string;
}): Promise<{
  success: boolean;
  asin?: string;
  message?: string;
  parsed_count?: number;
  items?: { text: string; rating?: number | null; title?: string | null }[];
  batch_result?: BatchAnalysisResult;
}> {
  return reqJson("/api/v2/fetch-product-reviews", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
