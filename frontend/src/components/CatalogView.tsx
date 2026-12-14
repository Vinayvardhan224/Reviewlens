import React, { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowUpRight,
  BookmarkCheck,
  BookmarkPlus,
  CheckCircle2,
  Copy,
  Layers,
  MessageSquare,
  Package,
  Printer,
  Scale,
  Search,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Star,
  ThumbsUp,
  X,
} from "lucide-react";
import { askProductSemantic, fetchProductDetail, fetchProducts, fetchProductVerdict } from "../api";
import type {
  ClusterPoint,
  DealbreakerRules,
  OverviewResponse,
  ProductDetail,
  ProductSummary,
  ProductVerdict,
  SemanticAskResponse,
} from "../types";
import { BlurSplitText, SpotlightCard } from "./AnimatedPrimitives";

interface Props {
  compareIds: string[];
  onToggleCompare: (id: string) => void;
  onGoCompare: () => void;
  shortlist: string[];
  onToggleShortlist: (id: string) => void;
  dealbreakers: DealbreakerRules;
  onUpdateDealbreakers: (rules: DealbreakerRules) => void;
  handoffProduct?: { productId: string; nonce: number } | null;
  spotlight?: OverviewResponse["corpus"]["spotlight"];
  onToast?: (msg: string) => void;
}

const CLUSTER_COLORS = ["#c2410c", "#1e40af", "#b45309", "#171614"];
const QUICK_QUESTIONS = [
  "Any overheating or defects?",
  "How is battery & charging?",
  "Durable long-term?",
  "Worth the price?",
];

const ProductThumb: React.FC<{ src?: string; brand?: string; size?: "sm" | "lg" }> = ({
  src,
  brand,
  size = "sm",
}) => {
  const [broken, setBroken] = useState(false);
  const dim = size === "lg" ? "w-16 h-16" : "w-14 h-14";
  if (!src || broken) {
    return (
      <div
        className={`${dim} rounded-lg border border-[var(--border)] surface-well flex flex-col items-center justify-center shrink-0 text-[var(--text-muted)]`}
      >
        <Package className="w-4 h-4 text-[#C2410C]" />
        {brand && (
          <span className="text-[9px] font-mono-tech font-bold uppercase mt-0.5 max-w-[90%] truncate">
            {brand.slice(0, 6)}
          </span>
        )}
      </div>
    );
  }
  return (
    <div
      className={`${dim} rounded-lg border border-[var(--border)] bg-white p-1 flex items-center justify-center shrink-0 overflow-hidden`}
    >
      <img
        src={src}
        alt={brand || "Product"}
        loading="lazy"
        onError={() => setBroken(true)}
        className="w-full h-full object-contain"
      />
    </div>
  );
};

function getBuyVerdict(avgRating: number, overallNss: number | null) {
  if (avgRating >= 4.3 && (overallNss === null || overallNss >= 20)) {
    return {
      label: "Recommended Buy",
      tone: "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900",
    };
  }
  if (avgRating >= 3.6) {
    return {
      label: "Balanced — Check Flaws",
      tone: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-900",
    };
  }
  return {
    label: "Proceed with Caution",
    tone: "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-900",
  };
}

export const CatalogView: React.FC<Props> = ({
  compareIds,
  onToggleCompare,
  onGoCompare,
  shortlist,
  onToggleShortlist,
  dealbreakers,
  onUpdateDealbreakers,
  handoffProduct,
  spotlight,
  onToast,
}) => {
  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [category, setCategory] = useState("All");
  const [brandFilter, setBrandFilter] = useState("All");
  const [shortlistOnly, setShortlistOnly] = useState(false);
  const [showRules, setShowRules] = useState(false);
  const [kwInput, setKwInput] = useState(dealbreakers.banned_keywords.join(", "));
  const [sortBy, setSortBy] = useState<"reviews" | "rating" | "price_asc">("reviews");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<ProductDetail | null>(null);
  const [verdict, setVerdict] = useState<ProductVerdict | null>(null);
  const [verdictLoading, setVerdictLoading] = useState(false);
  const [hoverPoint, setHoverPoint] = useState<ClusterPoint | null>(null);
  const [activeTopic, setActiveTopic] = useState<number | null>(null);
  const [askQuery, setAskQuery] = useState("");
  const [askLoading, setAskLoading] = useState(false);
  const [askResult, setAskResult] = useState<SemanticAskResponse | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchProducts({ category, search, sort_by: sortBy })
      .then((res) => {
        if (active) setProducts(res.items);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [category, search, sortBy]);

  useEffect(() => {
    setBrandFilter("All");
  }, [category]);

  const categories = [
    "All",
    "Audio & Headphones",
    "Tablets, E-Readers & TV",
    "Smart Home & Cameras",
    "Storage & Peripherals",
    "Charging & Cables",
  ];

  // Ranked top brands inside current category view
  const topBrands = useMemo(() => {
    const map = new Map<string, { brand: string; maxRating: number; count: number }>();
    for (const p of products) {
      if (!p.brand) continue;
      const cur = map.get(p.brand);
      if (!cur) {
        map.set(p.brand, { brand: p.brand, maxRating: p.avg_rating, count: 1 });
      } else {
        cur.maxRating = Math.max(cur.maxRating, p.avg_rating);
        cur.count += 1;
      }
    }
    return Array.from(map.values()).sort((a, b) => a.brand.localeCompare(b.brand));
  }, [products]);

  useEffect(() => {
    setKwInput(dealbreakers.banned_keywords.join(", "));
  }, [dealbreakers.banned_keywords]);

  useEffect(() => {
    if (handoffProduct?.productId) {
      openDetail(handoffProduct.productId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [handoffProduct?.nonce]);

  useEffect(() => {
    if (!selected) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelected(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selected]);

  const visibleProducts = useMemo(() => {
    return products.filter((p) => {
      if (brandFilter !== "All" && p.brand !== brandFilter) return false;
      if (shortlistOnly && !shortlist.includes(p.product_id)) return false;
      return true;
    });
  }, [products, brandFilter, shortlistOnly, shortlist]);

  const getRuleStatus = (p: ProductSummary): { ok: boolean; reasons: string[] } => {
    const fails: string[] = [];
    if (dealbreakers.min_rating > 0 && p.avg_rating < dealbreakers.min_rating) {
      fails.push(`< ${dealbreakers.min_rating.toFixed(1)}★`);
    }
    if (
      dealbreakers.min_overall_nss > -100 &&
      p.overall_nss !== null &&
      p.overall_nss < dealbreakers.min_overall_nss
    ) {
      fails.push(`NSS < ${dealbreakers.min_overall_nss}`);
    }
    return { ok: fails.length === 0, reasons: fails };
  };

  const openDetail = async (pid: string) => {
    setHoverPoint(null);
    setActiveTopic(null);
    setAskQuery("");
    setAskResult(null);
    setVerdict(null);
    setVerdictLoading(true);
    const d = await fetchProductDetail(pid);
    setSelected(d);
    if (d.clusters?.points?.length) {
      setHoverPoint(d.clusters.points[0]);
    }
    fetchProductVerdict(pid, dealbreakers)
      .then(setVerdict)
      .catch(() => null)
      .finally(() => setVerdictLoading(false));
  };

  const runSemanticAsk = async (question: string) => {
    if (!selected || !question.trim()) return;
    setAskQuery(question);
    setAskLoading(true);
    try {
      const res = await askProductSemantic(selected.product_id, question);
      setAskResult(res);
    } finally {
      setAskLoading(false);
    }
  };

  const handleAskProduct = (e: React.FormEvent) => {
    e.preventDefault();
    runSemanticAsk(askQuery);
  };

  const handleCompareToggle = (p: ProductSummary | ProductDetail) => {
    const removing = compareIds.includes(p.product_id);
    onToggleCompare(p.product_id);
    onToast?.(removing ? `Removed ${p.brand || "item"} from Compare` : `Added ${p.brand || "item"} to Compare`);
  };

  // Pick top positive & negative buyer quote inside selected drawer
  const highlightQuotes = useMemo(() => {
    if (!selected?.aspect_quotes) return { pos: null as string | null, neg: null as string | null };
    let pos: string | null = null;
    let neg: string | null = null;
    for (const quotes of Object.values(selected.aspect_quotes)) {
      for (const q of quotes) {
        if (!pos && q.sentiment === "POSITIVE" && q.text.length > 20) pos = q.text;
        if (!neg && q.sentiment === "NEGATIVE" && q.text.length > 20) neg = q.text;
      }
    }
    return { pos, neg };
  }, [selected]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <div className="text-xs font-mono-tech uppercase tracking-wider text-[#C2410C] dark:text-[#F59E0B] font-semibold">
            02 // Product Explorer &amp; Buyer Q&amp;A
          </div>
          <h1 className="font-serif-editorial text-2xl md:text-3xl tracking-tight mt-0.5">
            <BlurSplitText text="Top-Brand Product Insights & Buyer Themes" staggerMs={26} />
          </h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Inspect verified purchase ratings, feature pros &amp; cons, recurring buyer themes, and ask real reviews anything before buying.
          </p>
        </div>

        {compareIds.length >= 2 && (
          <button
            type="button"
            onClick={onGoCompare}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold bg-[#C2410C] text-[#FAF8F3] hover:bg-[#9A3412] btn-tactile cursor-pointer shrink-0"
          >
            <Scale className="w-3.5 h-3.5" />
            Compare {compareIds.length} Selected
          </button>
        )}
      </div>

      {/* Top Safe Picks vs Caution Spotlight Strip */}
      {spotlight && (spotlight.top_picks.length > 0 || spotlight.watch_outs.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <SpotlightCard
            spotlightColor="rgba(16, 185, 129, 0.10)"
            className="card-editorial motion-card-lift border-l-3 border-l-emerald-600"
          >
            <div className="p-3.5 space-y-2">
              <div className="flex items-center justify-between text-[11px] font-mono-tech uppercase text-emerald-700 dark:text-emerald-400 font-bold">
                <span>Top Verified Safe Picks</span>
                <span>Highest Composite Score</span>
              </div>
              <div className="space-y-1.5">
                {spotlight.top_picks.slice(0, 3).map((item) => (
                  <button
                    key={item.product_id}
                    type="button"
                    onClick={() => openDetail(item.product_id)}
                    className="w-full px-2.5 py-1.5 rounded surface-well border border-[var(--border)] hover:border-emerald-600 flex items-center justify-between gap-2 text-xs text-left cursor-pointer"
                  >
                    <span className="truncate font-semibold text-[var(--text-primary)]">
                      {item.brand ? `${item.brand} — ` : ""}{item.title}
                    </span>
                    <span className="font-mono-tech text-[11px] text-emerald-700 dark:text-emerald-400 shrink-0">
                      {item.avg_rating.toFixed(2)}&#9733; &middot; {item.overall_nss >= 0 ? "+" : ""}{item.overall_nss} NSS
                    </span>
                  </button>
                ))}
              </div>
            </div>
          </SpotlightCard>

          <SpotlightCard
            spotlightColor="rgba(217, 119, 6, 0.10)"
            className="card-editorial motion-card-lift border-l-3 border-l-amber-600"
          >
            <div className="p-3.5 space-y-2">
              <div className="flex items-center justify-between text-[11px] font-mono-tech uppercase text-amber-800 dark:text-amber-400 font-bold">
                <span>Watch-Out Spotlight</span>
                <span>Lowest Rated / Most Flaws</span>
              </div>
              <div className="space-y-1.5">
                {spotlight.watch_outs.slice(0, 3).map((item) => (
                  <button
                    key={item.product_id}
                    type="button"
                    onClick={() => openDetail(item.product_id)}
                    className="w-full px-2.5 py-1.5 rounded surface-well border border-[var(--border)] hover:border-amber-600 flex items-center justify-between gap-2 text-xs text-left cursor-pointer"
                  >
                    <span className="truncate font-semibold text-[var(--text-primary)]">
                      {item.brand ? `${item.brand} — ` : ""}{item.title}
                    </span>
                    <span className="font-mono-tech text-[11px] text-amber-800 dark:text-amber-400 shrink-0">
                      {item.avg_rating.toFixed(2)}&#9733; &middot; {item.overall_nss >= 0 ? "+" : ""}{item.overall_nss} NSS
                    </span>
                  </button>
                ))}
              </div>
            </div>
          </SpotlightCard>
        </div>
      )}

      {/* Filters & Top Brand Quick Strip */}
      <div className="card-editorial p-3.5 space-y-3">
        <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search companies (Sony, Bose, Apple, Samsung, Ring, Logitech, NETGEAR...) or product..."
              className="w-full pl-9 pr-3 py-1.5 text-xs rounded-md input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setShortlistOnly((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium border cursor-pointer transition-colors ${
                shortlistOnly
                  ? "bg-[#C2410C] text-[#FAF8F3] border-[#C2410C]"
                  : "border-[var(--border)] surface-well hover:border-[#C2410C]"
              }`}
            >
              <BookmarkCheck className="w-3.5 h-3.5" />
              Shortlist ({shortlist.length})
            </button>
            <button
              type="button"
              onClick={() => setShowRules((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium border cursor-pointer transition-colors ${
                showRules
                  ? "bg-[#171614] text-[#FAF8F3] border-[#171614] dark:bg-[#F59E0B] dark:text-[#171614]"
                  : "border-[var(--border)] surface-well hover:border-[#C2410C]"
              }`}
            >
              <SlidersHorizontal className="w-3.5 h-3.5" />
              Dealbreakers
            </button>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "reviews" | "rating" | "price_asc")}
              className="rounded-md input-editorial px-2.5 py-1.5 text-xs font-medium shrink-0"
            >
              <option value="reviews">Sort: Most Reviewed</option>
              <option value="rating">Sort: Highest Rated</option>
              <option value="price_asc">Sort: Lowest Price</option>
            </select>
          </div>
        </div>

        {showRules && (
          <div className="p-3 rounded-lg surface-well border border-[var(--border)] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <label className="space-y-1">
              <span className="text-[11px] font-mono-tech text-[var(--text-muted)] block">
                Min Avg Stars ({dealbreakers.min_rating.toFixed(1)}&#9733;)
              </span>
              <input
                type="range"
                min={0}
                max={4.6}
                step={0.1}
                value={dealbreakers.min_rating}
                onChange={(e) =>
                  onUpdateDealbreakers({ ...dealbreakers, min_rating: Number(e.target.value) })
                }
                className="w-full accent-[#C2410C]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[11px] font-mono-tech text-[var(--text-muted)] block">
                Max Bot Risk ({dealbreakers.max_fake_pct}%)
              </span>
              <input
                type="range"
                min={10}
                max={60}
                step={5}
                value={dealbreakers.max_fake_pct}
                onChange={(e) =>
                  onUpdateDealbreakers({ ...dealbreakers, max_fake_pct: Number(e.target.value) })
                }
                className="w-full accent-[#C2410C]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[11px] font-mono-tech text-[var(--text-muted)] block">
                Min Feature Score ({dealbreakers.min_overall_nss >= 0 ? `+${dealbreakers.min_overall_nss}` : dealbreakers.min_overall_nss})
              </span>
              <input
                type="range"
                min={-20}
                max={60}
                step={5}
                value={dealbreakers.min_overall_nss}
                onChange={(e) =>
                  onUpdateDealbreakers({ ...dealbreakers, min_overall_nss: Number(e.target.value) })
                }
                className="w-full accent-[#C2410C]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[11px] font-mono-tech text-[var(--text-muted)] block">
                Blocked Complaints (comma-separated)
              </span>
              <input
                type="text"
                value={kwInput}
                onChange={(e) => setKwInput(e.target.value)}
                onBlur={() =>
                  onUpdateDealbreakers({
                    ...dealbreakers,
                    banned_keywords: kwInput
                      .split(",")
                      .map((s) => s.trim())
                      .filter(Boolean),
                  })
                }
                placeholder="overheating, hinge, disconnect"
                className="w-full px-2.5 py-1 text-xs rounded input-editorial"
              />
            </label>
          </div>
        )}

        <div className="flex flex-wrap gap-1.5">
          {categories.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => setCategory(c)}
              className={`px-2.5 py-1 rounded-md text-xs font-medium whitespace-nowrap border cursor-pointer transition-colors ${
                category === c
                  ? "bg-[#C2410C] text-[#FAF8F3] border-[#C2410C]"
                  : "border-[var(--border)] surface-well hover:border-[#C2410C]"
              }`}
            >
              {c}
            </button>
          ))}
        </div>

        {topBrands.length > 1 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-2 border-t border-[var(--border)]">
            <span className="text-[11px] font-mono-tech text-[var(--text-muted)] mr-1">
              Companies ({topBrands.length}):
            </span>
            <button
              type="button"
              onClick={() => setBrandFilter("All")}
              className={`px-2 py-0.5 rounded-full text-[11px] border cursor-pointer ${
                brandFilter === "All"
                  ? "bg-[#171614] text-[#FAF8F3] border-[#171614] dark:bg-[#F59E0B] dark:text-[#171614]"
                  : "border-[var(--border)] surface-well hover:border-[#C2410C]"
              }`}
            >
              All ({products.length})
            </button>
            {topBrands.map((b) => (
              <button
                key={b.brand}
                type="button"
                onClick={() => setBrandFilter(brandFilter === b.brand ? "All" : b.brand)}
                className={`px-2 py-0.5 rounded-full text-[11px] border cursor-pointer transition-colors ${
                  brandFilter === b.brand
                    ? "bg-[#171614] text-[#FAF8F3] border-[#171614] dark:bg-[#F59E0B] dark:text-[#171614]"
                    : "border-[var(--border)] surface-well hover:border-[#C2410C]"
                }`}
              >
                {b.brand} <span className="text-amber-600 dark:text-amber-400 font-mono-tech">{b.maxRating.toFixed(1)}&#9733;</span>
              </button>
            ))}
          </div>
        )}
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((k) => (
            <div key={k} className="card-editorial p-4 h-48 animate-pulse surface-well" />
          ))}
        </div>
      ) : visibleProducts.length === 0 ? (
        <div className="card-editorial p-8 text-center text-xs text-[var(--text-muted)]">
          No products match this brand or search filter. Click <strong>All</strong> to reset.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {visibleProducts.map((p) => {
            const inCompare = compareIds.includes(p.product_id);
            const inShortlist = shortlist.includes(p.product_id);
            const ruleCheck = getRuleStatus(p);
            const topAspect = Object.entries(p.aspects).sort(
              (a, b) => b[1].mentions - a[1].mentions
            )[0];
            const h54 = (p.rating_hist?.["5"] || 0) + (p.rating_hist?.["4"] || 0);
            const h3 = p.rating_hist?.["3"] || 0;
            const h21 = (p.rating_hist?.["2"] || 0) + (p.rating_hist?.["1"] || 0);
            const hTot = Math.max(h54 + h3 + h21, 1);

            return (
              <motion.div
                key={p.product_id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
              >
                <SpotlightCard className="card-editorial motion-card-lift h-full hover:border-[#C2410C]">
                  <div className="p-4 flex flex-col justify-between gap-3 h-full">
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 min-w-0">
                      {p.brand && (
                        <span className="text-[11px] font-mono-tech font-bold px-2 py-0.5 rounded bg-[#C2410C]/10 text-[#C2410C] dark:text-[#F59E0B] shrink-0">
                          {p.brand}
                        </span>
                      )}
                      <span className="text-[11px] font-mono-tech px-2 py-0.5 rounded surface-well text-[var(--text-secondary)] truncate">
                        {p.category}
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <span className="text-[11px] font-mono-tech text-[var(--text-muted)]">
                        {p.review_count.toLocaleString()} revs
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          onToggleShortlist(p.product_id);
                          onToast?.(inShortlist ? `Removed ${p.brand || "item"} from Shortlist` : `Pinned ${p.brand || "item"} to Shortlist`);
                        }}
                        aria-label="Pin to Shortlist"
                        title={inShortlist ? "Pinned to Buying Shortlist" : "Save to Buying Shortlist"}
                        className={`p-1 rounded border cursor-pointer transition-colors ${
                          inShortlist
                            ? "border-[#C2410C] bg-[#C2410C]/15 text-[#C2410C]"
                            : "border-[var(--border)] text-[var(--text-muted)] hover:border-[#C2410C]"
                        }`}
                      >
                        {inShortlist ? <BookmarkCheck className="w-3.5 h-3.5" /> : <BookmarkPlus className="w-3.5 h-3.5" />}
                      </button>
                    </div>
                  </div>

                  <div className="flex items-start gap-3">
                    <ProductThumb src={p.image_url} brand={p.brand} size="sm" />
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <h3 className="text-sm font-bold leading-snug line-clamp-2">
                        {p.title}
                      </h3>
                      <div className="flex flex-wrap items-center gap-2.5 text-xs text-[var(--text-secondary)]">
                        <span className="inline-flex items-center gap-1 font-semibold text-[var(--text-primary)]">
                          <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" />
                          {p.avg_rating.toFixed(2)}
                        </span>
                        {p.price !== null && (
                          <span className="font-mono-tech font-semibold text-[var(--text-primary)]">
                            ${p.price.toFixed(2)}
                          </span>
                        )}
                        <span className="inline-flex items-center gap-1 text-[11px]">
                          <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                          {Math.round((p.verified_count / Math.max(p.review_count, 1)) * 100)}% verified
                        </span>
                        {(dealbreakers.min_rating > 0 || dealbreakers.min_overall_nss > 0) && (
                          <span
                            className={`inline-flex items-center gap-1 text-[10.5px] font-mono-tech px-1.5 py-0.5 rounded border ${
                              ruleCheck.ok
                                ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/35 dark:text-emerald-300 dark:border-emerald-900"
                                : "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/35 dark:text-amber-300 dark:border-amber-900"
                            }`}
                          >
                            {ruleCheck.ok ? "Passes Rules" : `Flagged: ${ruleCheck.reasons[0]}`}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Mini 5★–1★ Rating Distribution Bar */}
                  <div className="space-y-1">
                    <div className="h-1.5 rounded-full bg-stone-200 dark:bg-stone-800 overflow-hidden flex">
                      <div className="bg-emerald-600 h-full" style={{ width: `${(h54 / hTot) * 100}%` }} />
                      <div className="bg-stone-400 h-full" style={{ width: `${(h3 / hTot) * 100}%` }} />
                      <div className="bg-red-600 h-full" style={{ width: `${(h21 / hTot) * 100}%` }} />
                    </div>
                    <div className="flex justify-between text-[10px] font-mono-tech text-[var(--text-muted)]">
                      <span>{Math.round((h54 / hTot) * 100)}% positive stars</span>
                      <span>{Math.round((h21 / hTot) * 100)}% low (1–2&#9733;)</span>
                    </div>
                  </div>
                </div>

                {topAspect && (
                  <div className="text-[11px] px-2.5 py-1.5 rounded surface-well border border-[var(--border)] flex items-center justify-between">
                    <span className="text-[var(--text-secondary)]">
                      Top feature: <strong className="text-[var(--text-primary)]">{topAspect[0]}</strong>
                    </span>
                    <span
                      className={`font-mono-tech font-semibold ${
                        topAspect[1].nss >= 0 ? "text-emerald-600" : "text-red-600"
                      }`}
                    >
                      {topAspect[1].nss >= 0 ? "+" : ""}
                      {topAspect[1].nss} NSS
                    </span>
                  </div>
                )}

                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => openDetail(p.product_id)}
                    className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold bg-[#171614] text-[#FAF8F3] hover:bg-[#C2410C] dark:bg-[#C2410C] btn-tactile cursor-pointer"
                  >
                    <Layers className="w-3.5 h-3.5" />
                    Inspect &amp; Clusters
                  </button>
                  <button
                    type="button"
                    onClick={() => handleCompareToggle(p)}
                    className={`px-3 py-1.5 rounded-md text-xs font-semibold border cursor-pointer transition-colors ${
                      inCompare
                        ? "bg-[#C2410C]/15 text-[#C2410C] border-[#C2410C] dark:text-[#F59E0B]"
                        : "border-[var(--border)] hover:border-[#C2410C]"
                    }`}
                  >
                    {inCompare ? "Added" : "+ Compare"}
                  </button>
                </div>
                  </div>
                </SpotlightCard>
              </motion.div>
            );
          })}
        </div>
      )}

      {/* Floating Compare Tray when scrolled down */}
      {!selected && compareIds.length >= 2 && (
        <div className="fixed bottom-16 lg:bottom-6 left-1/2 -translate-x-1/2 z-30 no-print">
          <button
            type="button"
            onClick={onGoCompare}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-xs font-semibold bg-[#171614] text-[#FAF8F3] border border-[#C2410C] shadow-lg hover:bg-[#C2410C] transition-colors cursor-pointer whitespace-nowrap"
          >
            <Scale className="w-3.5 h-3.5 text-[#F59E0B]" />
            <span>{compareIds.length} products selected — Compare Now</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Product Deep-Dive & Interactive Buyer Insights Drawer */}
      {selected && (
        <div className="fixed inset-0 z-50 bg-stone-950/60 backdrop-blur-xs flex items-end md:items-center justify-center p-0 md:p-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="card-editorial w-full max-w-4xl max-h-[90vh] overflow-y-auto p-5 md:p-6 space-y-5 rounded-t-2xl md:rounded-xl"
          >
            <div className="flex items-start justify-between gap-4 border-b border-[var(--border)] pb-3">
              <div className="flex items-start gap-3 min-w-0">
                <ProductThumb src={selected.image_url} brand={selected.brand} size="lg" />
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono-tech">
                    <span className="text-[#C2410C] dark:text-[#F59E0B] uppercase font-bold">
                      {selected.brand} &middot; {selected.category}
                    </span>
                    <span className="text-[var(--text-muted)]">
                      {selected.review_count.toLocaleString()} reviews &middot; {selected.avg_rating.toFixed(2)}&#9733;
                    </span>
                    {selected.price !== null && (
                      <span className="font-semibold text-[var(--text-primary)]">${selected.price.toFixed(2)}</span>
                    )}
                    {(() => {
                      const v = getBuyVerdict(selected.avg_rating, selected.overall_nss);
                      return (
                        <span className={`px-2 py-0.5 rounded border text-[10.5px] font-semibold ${v.tone}`}>
                          {v.label}
                        </span>
                      );
                    })()}
                  </div>
                  <h2 className="font-serif-editorial text-xl leading-snug">{selected.title}</h2>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSelected(null)}
                aria-label="Close details"
                className="p-1.5 rounded-md border border-[var(--border)] surface-well hover:border-[#C2410C] cursor-pointer shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* "Should I Buy This?" Verdict Synthesizer Card */}
            {verdictLoading ? (
              <div className="p-4 rounded-lg surface-well border border-[var(--border)] h-20 animate-pulse" />
            ) : verdict && (
              <div className="card-carbon p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={`px-2.5 py-0.5 rounded font-mono-tech text-[11px] font-bold tracking-wider ${
                        verdict.action === "BUY"
                          ? "bg-emerald-600 text-white"
                          : verdict.action === "SKIP"
                          ? "bg-red-600 text-white"
                          : "bg-[#D97706] text-[#171614]"
                      }`}
                    >
                      {verdict.action}
                    </span>
                    <h3 className="text-sm font-bold text-[#FAF8F3]">{verdict.headline}</h3>
                  </div>
                  <div className="flex items-center gap-3 text-[11px] font-mono-tech text-[#D6CEC0]">
                    <span>Verified: <strong className="text-[#FAF8F3]">{verdict.verified_pct}%</strong></span>
                    <span>Bot Risk: <strong className="text-[#F59E0B]">{verdict.avg_fake_pct}%</strong></span>
                  </div>
                </div>
                <p className="text-xs text-[#E7E1D6] leading-relaxed">{verdict.summary}</p>
                {verdict.dealbreaker_hits.length > 0 && (
                  <div className="p-2.5 rounded bg-red-950/50 border border-red-700/60 text-[11px] text-red-200 flex items-start gap-2">
                    <ShieldAlert className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                    <div>
                      <strong>Dealbreaker Alert:</strong> {verdict.dealbreaker_hits.join(" ")}
                    </div>
                  </div>
                )}
                {verdict.passes_rules && (
                  <div className="inline-flex items-center gap-1.5 text-[11px] text-emerald-400 font-mono-tech">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    Passes your Buying Shortlist rules
                  </div>
                )}
                {verdict.alternative && (
                  <div className="pt-2 border-t border-white/10 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="text-[#D6CEC0]">
                      Higher-rated in {selected.category}:{" "}
                      <strong className="text-[#FAF8F3]">
                        {verdict.alternative.brand} ({verdict.alternative.avg_rating.toFixed(2)}&#9733;, {verdict.alternative.overall_nss >= 0 ? "+" : ""}{verdict.alternative.overall_nss} NSS)
                      </strong>
                    </span>
                    <button
                      type="button"
                      onClick={() => openDetail(verdict.alternative!.product_id)}
                      className="px-2.5 py-1 rounded bg-[#C2410C] text-[#FAF8F3] text-[11px] font-semibold hover:bg-[#9A3412] cursor-pointer"
                    >
                      Inspect Alternative
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Top Praise vs Top Warning Summary */}
            {(highlightQuotes.pos || highlightQuotes.neg) && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {highlightQuotes.pos && (
                  <div className="p-3 rounded-lg border border-emerald-200 dark:border-emerald-900 bg-emerald-50/70 dark:bg-emerald-950/25 text-xs space-y-1">
                    <div className="inline-flex items-center gap-1.5 font-bold text-emerald-700 dark:text-emerald-400">
                      <ThumbsUp className="w-3.5 h-3.5" />
                      Top Praised Highlight
                    </div>
                    <p className="text-[var(--text-primary)] italic line-clamp-2">&ldquo;{highlightQuotes.pos}&rdquo;</p>
                  </div>
                )}
                {highlightQuotes.neg && (
                  <div className="p-3 rounded-lg border border-amber-200 dark:border-amber-900 bg-amber-50/70 dark:bg-amber-950/25 text-xs space-y-1">
                    <div className="inline-flex items-center gap-1.5 font-bold text-amber-800 dark:text-amber-400">
                      <AlertTriangle className="w-3.5 h-3.5" />
                      Common Buyer Warning
                    </div>
                    <p className="text-[var(--text-primary)] italic line-clamp-2">&ldquo;{highlightQuotes.neg}&rdquo;</p>
                  </div>
                )}
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              {/* Buyer Discussion Themes Cluster Scatter */}
              <div className="lg:col-span-7 space-y-2.5">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
                    Buyer Discussion Themes
                  </h3>
                  <span className="text-[11px] font-mono-tech text-[var(--text-muted)]">
                    Tap any point to read review
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => setActiveTopic(null)}
                    className={`px-2 py-0.5 rounded text-[11px] border cursor-pointer ${
                      activeTopic === null
                        ? "bg-[#C2410C] text-[#FAF8F3] border-[#C2410C]"
                        : "border-[var(--border)] surface-well"
                    }`}
                  >
                    All topics
                  </button>
                  {selected.clusters.topics.map((t) => (
                    <button
                      key={t.cluster}
                      type="button"
                      onClick={() =>
                        setActiveTopic(activeTopic === t.cluster ? null : t.cluster)
                      }
                      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] border cursor-pointer ${
                        activeTopic === t.cluster
                          ? "bg-[#C2410C] text-[#FAF8F3] border-[#C2410C]"
                          : "border-[var(--border)] surface-well"
                      }`}
                    >
                      <span
                        className="w-2 h-2 rounded-full"
                        style={{
                          backgroundColor:
                            CLUSTER_COLORS[t.cluster % CLUSTER_COLORS.length],
                        }}
                      />
                      {t.label} ({t.count})
                    </button>
                  ))}
                </div>

                <div className="rounded-lg border border-[var(--border)] surface-well p-2">
                  <svg viewBox="0 0 420 220" className="w-full h-52">
                    <line x1="20" y1="110" x2="400" y2="110" stroke="#d6cec0" strokeDasharray="3 3" strokeWidth="0.8" />
                    <line x1="210" y1="15" x2="210" y2="205" stroke="#d6cec0" strokeDasharray="3 3" strokeWidth="0.8" />
                    {(() => {
                      const pts = selected.clusters.points || [];
                      if (!pts.length) return null;
                      const xs = pts.map((pt) => pt.x);
                      const ys = pts.map((pt) => pt.y);
                      const minX = Math.min(...xs);
                      const maxX = Math.max(...xs) || 1;
                      const minY = Math.min(...ys);
                      const maxY = Math.max(...ys) || 1;
                      const spanX = Math.max(maxX - minX, 0.01);
                      const spanY = Math.max(maxY - minY, 0.01);

                      return pts.map((pt, ptIdx) => {
                        const sx = 24 + ((pt.x - minX) / spanX) * 372;
                        const sy = 196 - ((pt.y - minY) / spanY) * 172;
                        const color = CLUSTER_COLORS[pt.cluster % CLUSTER_COLORS.length];
                        const dim = activeTopic !== null && pt.cluster !== activeTopic;
                        const isSel = hoverPoint?.id === pt.id;
                        return (
                          <motion.circle
                            key={pt.id}
                            initial={{ cx: 210, cy: 110, r: 0, opacity: 0 }}
                            animate={{
                              cx: sx,
                              cy: sy,
                              r: isSel ? 6 : 4,
                              opacity: dim ? 0.15 : isSel ? 1 : 0.78,
                            }}
                            transition={{
                              type: "spring",
                              stiffness: 260,
                              damping: 22,
                              delay: Math.min(ptIdx * 0.004, 0.35),
                            }}
                            fill={color}
                            stroke={isSel ? "#171614" : "#ffffff"}
                            strokeWidth={isSel ? 1.5 : 0.7}
                            className="cursor-pointer"
                            onMouseEnter={() => setHoverPoint(pt)}
                            onClick={() => setHoverPoint(pt)}
                          />
                        );
                      });
                    })()}
                  </svg>
                </div>

                {hoverPoint && (
                  <div className="p-3 rounded-lg border border-[var(--border)] surface-well text-xs space-y-1">
                    <div className="flex items-center justify-between font-mono-tech text-[11px] text-[var(--text-muted)]">
                      <span>Topic: {hoverPoint.topic}</span>
                      <span>
                        {hoverPoint.rating.toFixed(1)}&#9733; &middot; Tone {hoverPoint.compound >= 0 ? "+" : ""}
                        {hoverPoint.compound}
                      </span>
                    </div>
                    <p className="text-[var(--text-primary)] leading-relaxed">
                      &ldquo;{hoverPoint.snippet}&rdquo;
                    </p>
                  </div>
                )}
              </div>

              {/* Feature Scorecard & Ask Real Buyers */}
              <div className="lg:col-span-5 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
                  Feature Scorecard (Pros &amp; Cons)
                </h3>
                <div className="space-y-2.5">
                  {Object.entries(selected.aspects).map(([asp, st]) => (
                    <div key={asp} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold">{asp}</span>
                        <span className="font-mono-tech text-[11px]">
                          {st.nss >= 0 ? "+" : ""}
                          {st.nss} NSS ({st.mentions} mentions)
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-stone-200 dark:bg-stone-800 overflow-hidden flex">
                        <div
                          className="bg-emerald-600 h-full"
                          style={{
                            width: `${(st.positive / Math.max(st.mentions, 1)) * 100}%`,
                          }}
                        />
                        <div
                          className="bg-stone-400 dark:bg-stone-600 h-full"
                          style={{
                            width: `${(st.neutral / Math.max(st.mentions, 1)) * 100}%`,
                          }}
                        />
                        <div
                          className="bg-red-600 h-full"
                          style={{
                            width: `${(st.negative / Math.max(st.mentions, 1)) * 100}%`,
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>

                {/* Ask Real Buyers with One-Tap Question Chips */}
                <div className="pt-2 border-t border-[var(--border)] space-y-2.5">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
                      <MessageSquare className="w-3.5 h-3.5 text-[#C2410C] dark:text-[#F59E0B]" />
                      Ask Real Buyers
                    </div>
                    {askResult && (
                      <span className="text-[10.5px] font-mono-tech text-[var(--text-muted)]">
                        {askResult.latency_ms} ms
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {QUICK_QUESTIONS.map((qText) => (
                      <button
                        key={qText}
                        type="button"
                        onClick={() => runSemanticAsk(qText)}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] border border-[var(--border)] surface-well hover:border-[#C2410C] cursor-pointer"
                      >
                        <Sparkles className="w-2.5 h-2.5 text-[#C2410C]" />
                        {qText}
                      </button>
                    ))}
                  </div>

                  <form onSubmit={handleAskProduct} className="flex gap-2">
                    <input
                      type="text"
                      value={askQuery}
                      onChange={(e) => setAskQuery(e.target.value)}
                      placeholder="e.g. Does it overheat or break quickly?"
                      className="flex-1 px-2.5 py-1.5 text-xs rounded-md input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
                    />
                    <button
                      type="submit"
                      disabled={askLoading || !askQuery.trim()}
                      className="px-3 py-1.5 rounded-md text-xs font-semibold bg-[#C2410C] text-[#FAF8F3] hover:bg-[#9A3412] btn-tactile disabled:opacity-50 cursor-pointer"
                    >
                      {askLoading ? "..." : "Ask"}
                    </button>
                  </form>
                  {askResult && (
                    <div className="space-y-2 max-h-40 overflow-y-auto pr-1">
                      {askResult.matches.map((m) => (
                        <div
                          key={m.id}
                          className="p-2.5 rounded border border-[var(--border)] border-l-3 border-l-[#C2410C] surface-well text-xs space-y-0.5"
                        >
                          <div className="flex justify-between font-mono-tech text-[10px] text-[#C2410C] dark:text-[#F59E0B]">
                            <span>{Math.round(m.similarity * 100)}% relevance match</span>
                            <span>{m.rating.toFixed(1)}&#9733;</span>
                          </div>
                          <p className="text-[var(--text-primary)] line-clamp-2">
                            {m.review_text}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="pt-2 border-t border-[var(--border)]">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                    Recent Verified Buyer Reviews
                  </div>
                  <div className="space-y-2 max-h-44 overflow-y-auto pr-1">
                    {selected.sample_reviews.slice(0, 5).map((rv) => (
                      <div
                        key={rv.id}
                        className="p-2.5 rounded surface-well border border-[var(--border)] text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between font-mono-tech text-[10.5px] text-[var(--text-muted)]">
                          <span>{rv.rating.toFixed(1)}&#9733; Rating</span>
                          <span>{rv.verified_purchase ? "Verified" : "Unverified"}</span>
                        </div>
                        <p className="text-[var(--text-secondary)] line-clamp-3">
                          {rv.review_text}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap justify-between items-center gap-2 pt-2 border-t border-[var(--border)] no-print">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    onToggleShortlist(selected.product_id);
                    onToast?.(
                      shortlist.includes(selected.product_id)
                        ? "Removed from Buying Shortlist"
                        : "Pinned to Buying Shortlist"
                    );
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border border-[var(--border)] surface-well hover:border-[#C2410C] cursor-pointer"
                >
                  {shortlist.includes(selected.product_id) ? (
                    <>
                      <BookmarkCheck className="w-3.5 h-3.5 text-[#C2410C]" />
                      Shortlisted
                    </>
                  ) : (
                    <>
                      <BookmarkPlus className="w-3.5 h-3.5 text-[#C2410C]" />
                      Pin to Shortlist
                    </>
                  )}
                </button>
                {verdict && (
                  <>
                    <button
                      type="button"
                      onClick={() => {
                        const txt = [
                          `ReviewLens Verdict: ${verdict.action} — ${selected.brand} ${selected.title}`,
                          verdict.headline,
                          verdict.summary,
                          `Verified Owners: ${verdict.verified_pct}% | Avg Rating: ${selected.avg_rating.toFixed(2)}★ | Bot Risk: ${verdict.avg_fake_pct}%`,
                        ].join("\n");
                        navigator.clipboard?.writeText(txt);
                        onToast?.("Verdict summary copied");
                      }}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] cursor-pointer"
                    >
                      <Copy className="w-3.5 h-3.5" />
                      Copy Verdict
                    </button>
                    <button
                      type="button"
                      onClick={() => window.print()}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] cursor-pointer"
                    >
                      <Printer className="w-3.5 h-3.5" />
                      Print / PDF
                    </button>
                  </>
                )}
              </div>
              <button
                type="button"
                onClick={() => handleCompareToggle(selected)}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-[#C2410C] text-[#FAF8F3] hover:bg-[#9A3412] btn-tactile cursor-pointer"
              >
                <ArrowUpRight className="w-3.5 h-3.5" />
                {compareIds.includes(selected.product_id)
                  ? "Remove from Compare"
                  : "Add to Compare"}
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </div>
  );
};
