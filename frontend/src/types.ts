export type ViewTab = "lab" | "catalog" | "compare" | "batch" | "corpus";

export interface ModelResult {
  model: string;
  label: "POSITIVE" | "NEUTRAL" | "NEGATIVE";
  confidence: number;
  probs: {
    negative: number;
    neutral: number;
    positive: number;
  };
  latency_ms: number;
  score_signed: number;
  compound?: number;
}

export interface TokenItem {
  idx: number;
  text: string;
  pos: string;
  dep: string;
  disabled: boolean;
  is_punct: boolean;
  attribution: number;
  vader_valence: number;
}

export interface ClauseItem {
  clause: string;
  label: string;
  score: number;
  transformer_label: string | null;
  vader_compound: number;
  aspects: string[];
}

export interface DepNode {
  idx: number;
  text: string;
  pos: string;
  dep: string;
  head: number;
  is_root: boolean;
}

export interface DepArc {
  start: number;
  end: number;
  dir: "left" | "right";
  label: string;
  from_idx: number;
  to_idx: number;
}

export interface DepTriplet {
  target: string;
  opinion: string;
  relation: string;
  negated: boolean;
  phrase: string;
}

export interface StylometryMetric {
  key: string;
  label: string;
  value: number;
  hint: string;
}

export interface DeepAnalyzeResponse {
  active_text: string;
  disabled_count: number;
  category: string;
  rating: number | null;
  primary_verdict: string;
  models: ModelResult[];
  disagreement: string | null;
  rating_mismatch: string | null;
  tokens: TokenItem[];
  top_drivers: TokenItem[];
  clauses: ClauseItem[];
  dependency_graph: {
    nodes: DepNode[];
    arcs: DepArc[];
    triplets: DepTriplet[];
  };
  authenticity: {
    fake_probability: number;
    verdict: string;
    stylometry: StylometryMetric[];
  };
}

export interface AspectStat {
  positive: number;
  negative: number;
  neutral: number;
  mentions: number;
  nss: number;
}

export interface ProductSummary {
  product_id: string;
  title: string;
  category: string;
  brand: string;
  price: number | null;
  source_corpus: string;
  image_url: string;
  review_count: number;
  avg_rating: number;
  verified_count: number;
  rating_hist: Record<string, number>;
  aspects: Record<string, AspectStat>;
  overall_nss: number | null;
}

export interface ClusterPoint {
  id: number;
  x: number;
  y: number;
  cluster: number;
  topic: string;
  rating: number;
  compound: number;
  snippet: string;
}

export interface ProductDetail extends ProductSummary {
  clusters: {
    topics: { cluster: number; label: string; count: number }[];
    points: ClusterPoint[];
  };
  aspect_quotes: Record<string, { text: string; sentiment: string; rating: number }[]>;
  sample_reviews: {
    id: number;
    rating: number;
    sentiment_label: string;
    verified_purchase: number;
    helpful_votes: number;
    review_title: string;
    review_text: string;
  }[];
}

export interface CorpusSearchResult {
  total: number;
  page: number;
  page_size: number;
  query_ms: number;
  items: {
    id: number;
    product_id: string;
    product_title: string;
    category: string;
    source_corpus: string;
    rating: number;
    sentiment_label: string;
    is_fake_label: number | null;
    verified_purchase: number;
    helpful_votes: number;
    review_title: string;
    review_text: string;
  }[];
}

export interface CompareResponse {
  valid: boolean;
  reason?: string;
  verdict?: string;
  winner_id?: string | null;
  margin?: number;
  leaderboard?: { product_id: string; title: string; composite_score: number; overall_nss: number }[];
  aspect_matrix?: {
    aspect: string;
    scores: Record<string, { mentions: number; nss: number | null }>;
    winner_id: string | null;
    insufficient_evidence: boolean;
  }[];
  products: ProductDetail[];
}

export interface SpotlightItem {
  product_id: string;
  title: string;
  category: string;
  brand: string;
  price?: number | null;
  review_count: number;
  avg_rating: number;
  verified_pct: number;
  overall_nss: number;
}

export interface OverviewResponse {
  corpus: {
    db_ready: boolean;
    total_reviews?: number;
    total_products?: number;
    by_source?: Record<string, number>;
    categories?: { category: string; count: number }[];
    spotlight?: {
      top_picks: SpotlightItem[];
      watch_outs: SpotlightItem[];
    };
  };
  benchmarks: Record<string, any> | null;
}

export interface AuthUser {
  display_name: string;
  identifier: string;
  tier: string;
  auth_method: string;
  email_verified?: boolean;
  member_since?: string;
}

export interface AuthCapabilities {
  smtp_configured: boolean;
  demo_mode: boolean;
  google_oauth_configured?: boolean;
  lan_urls: string[];
}

export interface DealbreakerRules {
  min_rating: number;
  max_fake_pct: number;
  min_overall_nss: number;
  banned_keywords: string[];
}

export interface ProductVerdict {
  product_id: string;
  action: "BUY" | "WAIT & CHECK" | "SKIP";
  headline: string;
  summary: string;
  synthesis_mode: string;
  verified_pct: number;
  overall_nss: number;
  avg_fake_pct: number;
  flagged_fake_pct: number;
  strengths: { aspect: string; mentions: number; nss: number }[];
  weaknesses: { aspect: string; mentions: number; nss: number }[];
  reasons: string[];
  dealbreaker_hits: string[];
  passes_rules: boolean;
  positive_quote?: string | null;
  warning_quote?: string | null;
  alternative?: {
    product_id: string;
    title: string;
    brand: string;
    avg_rating: number;
    overall_nss: number;
    review_count: number;
    price?: number | null;
  } | null;
}

export interface WorkspacePayload {
  saved_items: SavedInsightItem[];
  shortlist: string[];
  dealbreakers: DealbreakerRules;
  updated_at?: number;
  backend?: string;
}

export interface SemanticAskMatch {
  id: number;
  rating: number;
  verified_purchase: boolean;
  similarity: number;
  review_text: string;
}

export interface SemanticAskResponse {
  question: string;
  method: string;
  latency_ms: number;
  matches: SemanticAskMatch[];
}

export interface BatchAspectSummary {
  category: string;
  total_mentions: number;
  positive_mentions: number;
  negative_mentions: number;
  neutral_mentions: number;
  average_sentiment: number;
  net_sentiment_score: number;
  sentiment_ratio: Record<string, number>;
  sample_positive_quotes: string[];
  sample_negative_quotes: string[];
}

export interface BatchTopicCluster {
  topic_id: number;
  label: string;
  keywords: string[];
  sample_reviews: string[];
}

export interface BatchExecutiveSummary {
  net_sentiment_score: number;
  csat_score: number;
  sentiment_distribution: Record<string, number>;
  sentiment_percentages: Record<string, number>;
  strengths: string[];
  weaknesses: string[];
  opportunities: string[];
  threats: string[];
  actionable_recommendations: {
    category?: string;
    priority?: string;
    badge_color?: string;
    title?: string;
    recommended_action?: string;
    responsible_team?: string;
    negative_mentions?: number;
    net_sentiment_score?: number;
    sample_complaint?: string;
  }[];
}

export interface BatchAnalysisResult {
  total_reviews: number;
  valid_reviews: number;
  spam_reviews: number;
  overall_sentiment_distribution: Record<string, number>;
  overall_sentiment_percentages: Record<string, number>;
  average_compound_score: number;
  executive_summary: BatchExecutiveSummary;
  aspect_summaries: BatchAspectSummary[];
  top_positive_keywords: { term?: string; score?: number }[];
  top_negative_keywords: { term?: string; score?: number }[];
  topics: BatchTopicCluster[];
  timeline?: { period?: string; positive?: number; negative?: number; neutral?: number; count?: number }[] | null;
  reviews: {
    id?: string | null;
    original_text: string;
    rating?: number | null;
    predicted_rating: number;
    sentiment: { label: string; compound: number; primary_emotion?: string | null };
    spam: { is_spam: boolean; spam_score: number; has_mismatch: boolean; reasons: string[] };
    detected_aspects: string[];
  }[];
}

export interface SavedInsightItem {
  id: string;
  kind: "review" | "compare" | "batch";
  title: string;
  subtitle: string;
  savedAt: string;
  payload: Record<string, any>;
}
