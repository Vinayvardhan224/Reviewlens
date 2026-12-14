import React, { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  AlertCircle,
  BookmarkCheck,
  BookmarkPlus,
  CheckCircle2,
  Package,
  Plus,
  Printer,
  Scale,
  Trophy,
  X,
} from "lucide-react";
import { compareProducts, fetchProducts } from "../api";
import type { CompareResponse, DealbreakerRules, ProductSummary, SavedInsightItem } from "../types";

interface Props {
  compareIds: string[];
  onSetCompareIds: (ids: string[]) => void;
  onSaveInsight?: (item: SavedInsightItem) => void;
  shortlist?: string[];
  onToggleShortlist?: (id: string) => void;
  dealbreakers?: DealbreakerRules;
  onToast?: (msg: string) => void;
}

const CompareThumb: React.FC<{ src?: string; brand?: string }> = ({ src, brand }) => {
  const [broken, setBroken] = useState(false);
  if (!src || broken) {
    return (
      <div className="w-11 h-11 rounded-md border border-[var(--border)] surface-well flex items-center justify-center shrink-0">
        <Package className="w-4 h-4 text-[#C2410C]" />
      </div>
    );
  }
  return (
    <div className="w-11 h-11 rounded-md border border-[var(--border)] bg-white p-1 flex items-center justify-center shrink-0 overflow-hidden">
      <img
        src={src}
        alt={brand || "Product"}
        onError={() => setBroken(true)}
        className="w-full h-full object-contain"
      />
    </div>
  );
};

const RADAR_PALETTE = [
  { stroke: "#C2410C", fill: "rgba(194, 65, 12, 0.18)" },
  { stroke: "#1E40AF", fill: "rgba(30, 64, 175, 0.16)" },
  { stroke: "#B45309", fill: "rgba(180, 83, 9, 0.16)" },
];

function formatSelectOption(p: ProductSummary): string {
  const prefix = p.brand ? `${p.brand} — ` : "";
  const clean = p.title.trim();
  const limit = 40;
  const trimmed = clean.length > limit ? `${clean.slice(0, limit).replace(/\s+\S*$/, "")}...` : clean;
  return `${prefix}${trimmed} (${p.review_count})`;
}

const CompareRadarChart: React.FC<{
  products: CompareResponse["products"];
  matrix: NonNullable<CompareResponse["aspect_matrix"]>;
}> = ({ products, matrix }) => {
  const axes = matrix
    .filter(
      (row) =>
        products.filter((p) => row.scores[p.product_id]?.nss !== null && row.scores[p.product_id]?.nss !== undefined).length >= 2
    )
    .slice(0, 6);

  if (axes.length < 3) return null;

  const cx = 170;
  const cy = 128;
  const radius = 84;
  const n = axes.length;

  const polar = (idx: number, frac: number) => {
    const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / n;
    return [cx + radius * frac * Math.cos(angle), cy + radius * frac * Math.sin(angle)] as const;
  };

  return (
    <div className="card-editorial p-4 grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
      <div className="lg:col-span-5 space-y-2.5">
        <div className="text-[11px] font-mono-tech uppercase tracking-wider text-[#C2410C] dark:text-[#F59E0B] font-semibold">
          Feature Strength Radar
        </div>
        <h2 className="text-sm font-bold">Visual Polarity Overlay Across Shared Aspects</h2>
        <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
          Outer ring represents +100 Net Sentiment; inner ring represents negative feedback. Larger area shows broader buyer satisfaction.
        </p>
        <div className="space-y-1.5 pt-1">
          {products.map((p, idx) => {
            const col = RADAR_PALETTE[idx % RADAR_PALETTE.length];
            return (
              <div key={p.product_id} className="flex items-center gap-2 text-xs">
                <span
                  className="w-3 h-3 rounded-xs shrink-0"
                  style={{ backgroundColor: col.stroke }}
                />
                <span className="font-medium truncate">
                  {p.brand ? `${p.brand} — ` : ""}{p.title.slice(0, 42)}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      <div className="lg:col-span-7 flex justify-center">
        <svg viewBox="0 0 340 256" className="w-full max-w-sm h-60 select-none">
          {[0.33, 0.66, 1.0].map((ring) => {
            const pts = Array.from({ length: n })
              .map((_, i) => polar(i, ring).join(","))
              .join(" ");
            return (
              <polygon
                key={ring}
                points={pts}
                fill="none"
                stroke="var(--border)"
                strokeDasharray={ring < 1 ? "3 3" : undefined}
                strokeWidth={ring === 1 ? 1.2 : 0.8}
              />
            );
          })}
          {axes.map((row, i) => {
            const [xEnd, yEnd] = polar(i, 1.0);
            const [lx, ly] = polar(i, 1.18);
            const anchor = Math.abs(lx - cx) < 12 ? "middle" : lx > cx ? "start" : "end";
            return (
              <g key={row.aspect}>
                <line x1={cx} y1={cy} x2={xEnd} y2={yEnd} stroke="var(--border)" strokeWidth={0.8} />
                <text
                  x={lx}
                  y={ly + 3}
                  textAnchor={anchor}
                  fontSize="9.5"
                  fontWeight={600}
                  fill="var(--text-secondary)"
                >
                  {row.aspect.length > 14 ? `${row.aspect.slice(0, 13)}..` : row.aspect}
                </text>
              </g>
            );
          })}
          {products.map((p, pIdx) => {
            const col = RADAR_PALETTE[pIdx % RADAR_PALETTE.length];
            const pts = axes
              .map((row, i) => {
                const raw = row.scores[p.product_id]?.nss;
                const norm = raw === null || raw === undefined ? 0.25 : Math.min(Math.max((raw + 100) / 200, 0.12), 1);
                return polar(i, norm).join(",");
              })
              .join(" ");
            return (
              <polygon
                key={p.product_id}
                points={pts}
                fill={col.fill}
                stroke={col.stroke}
                strokeWidth={2}
              />
            );
          })}
        </svg>
      </div>
    </div>
  );
};

export const CompareView: React.FC<Props> = ({
  compareIds,
  onSetCompareIds,
  onSaveInsight,
  shortlist = [],
  onToggleShortlist,
  dealbreakers,
  onToast,
}) => {
  const [allProducts, setAllProducts] = useState<ProductSummary[]>([]);
  const [catFilter, setCatFilter] = useState("All");
  const [showThird, setShowThird] = useState(false);
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    fetchProducts({ sort_by: "reviews" }).then((res) => {
      setAllProducts(res.items);
      if (compareIds.length < 2 && res.items.length >= 2) {
        const byCat: Record<string, ProductSummary[]> = {};
        for (const p of res.items) {
          byCat[p.category] = byCat[p.category] || [];
          byCat[p.category].push(p);
        }
        const preferred = ["Audio & Headphones", "Tablets, E-Readers & TV", "Smart Home & Cameras"];
        const pairGroup =
          preferred.map((c) => byCat[c]).find((g) => g && g.length >= 2) ||
          Object.values(byCat).find((g) => g.length >= 2);
        if (pairGroup) {
          onSetCompareIds([pairGroup[0].product_id, pairGroup[1].product_id]);
        }
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (compareIds.length >= 3) setShowThird(true);
  }, [compareIds.length]);

  useEffect(() => {
    if (compareIds.length < 2) {
      setResult(null);
      return;
    }
    setLoading(true);
    setError(null);
    setSavedNotice(false);
    compareProducts(compareIds)
      .then((res) => setResult(res))
      .catch((e) => setError(e?.message || "Comparison failed."))
      .finally(() => setLoading(false));
  }, [compareIds]);

  const categories = useMemo(
    () => [
      "All",
      "Audio & Headphones",
      "Tablets, E-Readers & TV",
      "Smart Home & Cameras",
      "Storage & Peripherals",
      "Charging & Cables",
    ],
    []
  );

  const selectableProducts = useMemo(() => {
    if (catFilter === "All") return allProducts;
    return allProducts.filter((p) => p.category === catFilter);
  }, [allProducts, catFilter]);

  const handleCategoryAutoPair = (cat: string) => {
    setCatFilter(cat);
    if (cat !== "All") {
      const matches = allProducts.filter((p) => p.category === cat);
      if (matches.length >= 2) {
        onSetCompareIds([matches[0].product_id, matches[1].product_id]);
      }
    }
  };

  const handleSelectChange = (slotIdx: number, newId: string) => {
    const next = [...compareIds];
    next[slotIdx] = newId;
    onSetCompareIds(Array.from(new Set(next.filter(Boolean))));
  };

  const removeSlot = (slotIdx: number) => {
    const next = compareIds.filter((_, idx) => idx !== slotIdx);
    onSetCompareIds(next);
    setShowThird(false);
  };

  const slotCount = showThird || compareIds.length >= 3 ? 3 : 2;
  const maxBuyScore = Math.max(
    ...(result?.leaderboard?.map((l) => Math.max(l.composite_score, 1)) || [100]),
    100
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <div className="text-xs font-mono-tech uppercase tracking-wider text-[#C2410C] dark:text-[#F59E0B] font-semibold">
            03 // Side-by-Side Product Comparison
          </div>
          <h1 className="font-serif-editorial text-2xl md:text-3xl tracking-tight mt-0.5">
            Head-to-Head Product Showdown
          </h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Compare 2 or 3 products in the same category across verified buyer satisfaction, durability, and feature winners.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0 no-print">
          {slotCount === 2 && (
            <button
              type="button"
              onClick={() => setShowThird(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border border-[var(--border)] surface-well hover:border-[#C2410C] cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5 text-[#C2410C]" />
              Add 3rd Product
            </button>
          )}
          {result && result.valid && onSaveInsight && (
            <button
              type="button"
              onClick={() => {
                onSaveInsight({
                  id: `cmp_${Date.now()}`,
                  kind: "compare",
                  title: result.products.map((p) => p.brand || p.title.slice(0, 18)).join(" vs "),
                  subtitle: result.verdict || "Saved product comparison",
                  savedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
                  payload: { productIds: compareIds },
                });
                setSavedNotice(true);
                onToast?.("Saved comparison to bookmarks");
              }}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] cursor-pointer"
            >
              {savedNotice ? (
                <>
                  <BookmarkCheck className="w-3.5 h-3.5 text-emerald-600" />
                  Saved
                </>
              ) : (
                <>
                  <BookmarkPlus className="w-3.5 h-3.5 text-[#C2410C]" />
                  Save Matchup
                </>
              )}
            </button>
          )}
          {result && result.valid && (
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border border-transparent bg-[#171614] text-[#FAF8F3] hover:bg-[#C2410C] dark:bg-[#C2410C] cursor-pointer"
            >
              <Printer className="w-3.5 h-3.5" />
              Save PDF / Print
            </button>
          )}
        </div>
      </div>

      {/* Category Quick Filter + 2-or-3 Product Selectors */}
      <div className="card-editorial p-4 space-y-3 no-print">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-mono-tech text-[var(--text-muted)] mr-1">
            Category:
          </span>
          {categories.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => handleCategoryAutoPair(c)}
              className={`px-2.5 py-1 rounded-md text-[11px] font-medium border cursor-pointer transition-colors ${
                catFilter === c
                  ? "bg-[#C2410C] text-[#FAF8F3] border-[#C2410C]"
                  : "border-[var(--border)] surface-well hover:border-[#C2410C]"
              }`}
            >
              {c}
            </button>
          ))}
        </div>

        <div className={`grid grid-cols-1 ${slotCount === 3 ? "md:grid-cols-3" : "md:grid-cols-2"} gap-3`}>
          {Array.from({ length: slotCount }).map((_, slot) => (
            <div key={slot} className="text-xs font-medium space-y-1">
              <div className="flex items-center justify-between text-[var(--text-muted)]">
                <span>Product {slot + 1}</span>
                {slot === 2 && (
                  <button
                    type="button"
                    onClick={() => removeSlot(2)}
                    className="inline-flex items-center gap-0.5 text-[11px] text-[#C2410C] hover:underline cursor-pointer"
                  >
                    <X className="w-3 h-3" />
                    Remove
                  </button>
                )}
              </div>
              <select
                value={compareIds[slot] || ""}
                onChange={(e) => handleSelectChange(slot, e.target.value)}
                className="w-full rounded-md input-editorial px-3 py-2 text-xs"
              >
                <option value="">Choose a product...</option>
                {selectableProducts.map((p) => (
                  <option key={p.product_id} value={p.product_id}>
                    {formatSelectOption(p)}
                  </option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg border border-red-200 bg-red-50 text-red-700 text-xs dark:bg-red-950/30 dark:border-red-900 dark:text-red-300">
          {error}
        </div>
      )}

      {loading && (
        <div className="card-editorial p-6 h-40 animate-pulse surface-well" />
      )}

      {result && !result.valid && (
        <div className="p-4 rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-950/30 dark:border-amber-800 flex gap-3 items-start text-xs text-amber-900 dark:text-amber-200">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold">Same-Category Rule</div>
            <div>{result.reason}</div>
          </div>
        </div>
      )}

      {result && result.valid && (
        <div className="space-y-4">
          {/* Deep Carbon Winner Banner + 2/3-Column Leaderboard */}
          <div className="card-carbon p-5 space-y-4">
            <div className="flex items-start gap-3">
              {result.winner_id ? (
                <Trophy className="w-5 h-5 text-[#F59E0B] shrink-0 mt-0.5" />
              ) : (
                <Scale className="w-5 h-5 text-[#D6CEC0] shrink-0 mt-0.5" />
              )}
              <div>
                <div className="text-[11px] font-mono-tech uppercase text-[#F59E0B] font-semibold">
                  Comparison Verdict
                </div>
                <div className="text-sm sm:text-base font-bold text-[#FAF8F3] mt-0.5">
                  {result.verdict}
                </div>
              </div>
            </div>

            {result.leaderboard && (
              <div
                className={`grid grid-cols-1 ${
                  result.leaderboard.length >= 3 ? "md:grid-cols-3" : "md:grid-cols-2"
                } gap-3 pt-2 border-t border-white/10`}
              >
                {result.leaderboard.map((lb, idx) => {
                  const matchedProd = result.products.find((p) => p.product_id === lb.product_id);
                  const isWinner = result.winner_id === lb.product_id;
                  const isShortlisted = shortlist.includes(lb.product_id);
                  const pct = Math.min(Math.max((lb.composite_score / maxBuyScore) * 100, 8), 100);
                  const failsRule =
                    dealbreakers &&
                    matchedProd &&
                    ((dealbreakers.min_rating > 0 && matchedProd.avg_rating < dealbreakers.min_rating) ||
                      (dealbreakers.min_overall_nss > -100 && lb.overall_nss < dealbreakers.min_overall_nss));
                  return (
                    <div
                      key={lb.product_id}
                      className={`p-3 rounded-lg border ${
                        isWinner
                          ? "bg-white/10 border-[#C2410C]"
                          : "bg-white/5 border-white/10"
                      } space-y-2`}
                    >
                      <div className="flex items-center gap-3">
                        <CompareThumb src={matchedProd?.image_url} brand={matchedProd?.brand} />
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[11px] font-mono-tech text-[#F59E0B] uppercase truncate">
                              {matchedProd?.brand || `Option ${idx + 1}`} {isWinner ? "· WINNER" : ""}
                            </span>
                            <span className="font-mono-tech text-xs font-bold text-[#FAF8F3] shrink-0">
                              Buy Score {lb.composite_score}
                            </span>
                          </div>
                          <div className="text-xs font-semibold text-[#FAF8F3] truncate mt-0.5">
                            {lb.title}
                          </div>
                          <div className="flex items-center justify-between gap-2 mt-1">
                            {dealbreakers ? (
                              <span className={`text-[10px] font-mono-tech ${failsRule ? "text-amber-300" : "text-emerald-300"}`}>
                                {failsRule ? "Below dealbreaker threshold" : "Passes dealbreakers"}
                              </span>
                            ) : (
                              <span />
                            )}
                            {onToggleShortlist && (
                              <button
                                type="button"
                                onClick={() => onToggleShortlist(lb.product_id)}
                                className={`text-[10px] font-mono-tech px-1.5 py-0.5 rounded border cursor-pointer ${
                                  isShortlisted
                                    ? "border-[#C2410C] bg-[#C2410C] text-[#FAF8F3]"
                                    : "border-white/20 text-[#D6CEC0] hover:border-[#C2410C]"
                                }`}
                              >
                                {isShortlisted ? "Shortlisted" : "+ Shortlist"}
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                      <div className="h-2 rounded-full bg-white/10 overflow-hidden">
                        <motion.div
                          initial={{ width: 0 }}
                          animate={{ width: `${pct}%` }}
                          transition={{ duration: 0.45 }}
                          className={`h-full rounded-full ${isWinner ? "bg-[#C2410C]" : "bg-[#B45309]"}`}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Optional Feature Strength Radar Chart (>=3 shared aspects) */}
          {result.aspect_matrix && result.aspect_matrix.length >= 3 && (
            <CompareRadarChart products={result.products} matrix={result.aspect_matrix} />
          )}

          {/* Detailed Feature Matrix with Visual Mini Bars */}
          <div className="card-editorial overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[var(--border)] surface-well">
                  <th className="p-3 font-semibold">Feature</th>
                  {result.products.map((p) => (
                    <th key={p.product_id} className="p-3 font-semibold min-w-44">
                      {p.brand ? `${p.brand} — ` : ""}{p.title.slice(0, 40)}
                    </th>
                  ))}
                  <th className="p-3 font-semibold">Category Winner</th>
                </tr>
              </thead>
              <tbody>
                {result.aspect_matrix?.map((row) => (
                  <tr
                    key={row.aspect}
                    className="border-b border-[var(--border)] last:border-0"
                  >
                    <td className="p-3 font-semibold">{row.aspect}</td>
                    {result.products.map((p) => {
                      const sc = row.scores[p.product_id];
                      const isWin = row.winner_id === p.product_id;
                      const barPct = sc && sc.nss !== null ? Math.min(Math.max(Math.abs(sc.nss), 6), 100) : 0;
                      return (
                        <td key={p.product_id} className="p-3 font-mono-tech">
                          {sc && sc.nss !== null ? (
                            <div className="space-y-1 max-w-44">
                              <span
                                className={`inline-flex items-center gap-1 ${
                                  isWin ? "text-emerald-700 dark:text-emerald-400 font-bold" : ""
                                }`}
                              >
                                {isWin && <CheckCircle2 className="w-3.5 h-3.5" />}
                                {sc.nss >= 0 ? "+" : ""}
                                {sc.nss} NSS ({sc.mentions})
                              </span>
                              <div className="h-1.5 rounded-full bg-stone-200 dark:bg-stone-800 overflow-hidden">
                                <div
                                  className={`h-full rounded-full ${
                                    sc.nss >= 0 ? (isWin ? "bg-emerald-600" : "bg-[#C2410C]") : "bg-red-600"
                                  }`}
                                  style={{ width: `${barPct}%` }}
                                />
                              </div>
                            </div>
                          ) : (
                            <span className="text-[var(--text-muted)]">No evidence (0)</span>
                          )}
                        </td>
                      );
                    })}
                    <td className="p-3 text-xs">
                      {row.insufficient_evidence ? (
                        <span className="text-[var(--text-muted)]">Gated (&lt;3 mentions)</span>
                      ) : row.winner_id ? (
                        <span className="font-semibold text-[#C2410C] dark:text-[#F59E0B]">
                          {result.products
                            .find((x) => x.product_id === row.winner_id)
                            ?.brand || result.products.find((x) => x.product_id === row.winner_id)?.title.slice(0, 24)}
                        </span>
                      ) : (
                        <span className="text-[var(--text-muted)]">Tie</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
