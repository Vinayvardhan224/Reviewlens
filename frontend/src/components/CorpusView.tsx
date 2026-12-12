import React, { useEffect, useState } from "react";
import { ArrowUpRight, BarChart3, ChevronLeft, ChevronRight, Download, Search } from "lucide-react";
import { searchCorpus } from "../api";
import type { CorpusSearchResult } from "../types";

interface Props {
  onSendToCheck?: (text: string, rating: number | null) => void;
  onSummarizeResults?: (
    reviews: { text: string; rating?: number | null; title?: string | null }[],
    label: string
  ) => void;
  onToast?: (msg: string) => void;
}

const ISSUE_PRESETS = [
  "overheating",
  "battery drain",
  "charging speed",
  "broken",
  "sound quality",
  "warranty",
];

function csvEscape(v: string | number | null | undefined): string {
  const s = String(v ?? "").replace(/"/g, '""');
  return `"${s}"`;
}

export const CorpusView: React.FC<Props> = ({
  onSendToCheck,
  onSummarizeResults,
  onToast,
}) => {
  const [q, setQ] = useState("");
  const [submittedQ, setSubmittedQ] = useState("");
  const [rating, setRating] = useState<number | null>(null);
  const [fakeFilter, setFakeFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<CorpusSearchResult | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    searchCorpus({
      q: submittedQ,
      source: "all",
      rating,
      fake_filter: fakeFilter,
      page,
      page_size: 16,
    })
      .then((res) => {
        if (active) setData(res);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [submittedQ, rating, fakeFilter, page]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setSubmittedQ(q);
  };

  const applyPreset = (phrase: string) => {
    setQ(phrase);
    setPage(1);
    setSubmittedQ(phrase);
  };

  const handleExportCsv = () => {
    if (!data?.items?.length) return;
    const header = "product_title,category,rating,text";
    const rows = data.items.map((it) =>
      [
        csvEscape(it.product_title),
        csvEscape(it.category),
        it.rating ?? "",
        csvEscape(it.review_text),
      ].join(",")
    );
    const blob = new Blob([[header, ...rows].join("\n")], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `reviewlens-${(submittedQ || "reviews").replace(/[^a-z0-9]+/gi, "-").toLowerCase()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    onToast?.(`Exported ${data.items.length} reviews as CSV`);
  };

  const handleSummarizeInBatch = () => {
    if (!data?.items?.length || !onSummarizeResults) return;
    const label = submittedQ
      ? `Search: "${submittedQ}" (${data.items.length} reviews)`
      : `Filtered Reviews (${data.items.length} items)`;
    onSummarizeResults(
      data.items.map((it) => ({
        text: it.review_text,
        rating: it.rating ? Number(it.rating) : null,
        title: it.product_title || null,
      })),
      label
    );
  };

  return (
    <div className="space-y-5">
      <div>
        <div className="text-xs font-mono-tech uppercase tracking-wider text-[#C2410C] dark:text-[#F59E0B] font-semibold">
          05 // Verified Buyer Feedback Lookup
        </div>
        <h1 className="font-serif-editorial text-2xl md:text-3xl tracking-tight mt-0.5">
          Search Real Customer Reviews &amp; Issues
        </h1>
        <p className="text-sm text-[var(--text-secondary)] mt-1">
          Look up recurring hardware complaints, durability experiences, or suspicious hype patterns—and turn any search directly into a Batch SWOT report.
        </p>
      </div>

      {/* Common Issue Chips */}
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-xs text-[var(--text-muted)] mr-1">Common checks:</span>
        {ISSUE_PRESETS.map((phrase) => (
          <button
            key={phrase}
            type="button"
            onClick={() => applyPreset(phrase)}
            className={`px-2.5 py-1 rounded-full text-xs border cursor-pointer transition-colors ${
              submittedQ === phrase
                ? "bg-[#C2410C] text-[#FAF8F3] border-[#C2410C]"
                : "border-[var(--border)] surface-well hover:border-[#C2410C]"
            }`}
          >
            {phrase}
          </button>
        ))}
        {submittedQ && (
          <button
            type="button"
            onClick={() => applyPreset("")}
            className="px-2.5 py-1 rounded-full text-xs text-[#C2410C] hover:underline cursor-pointer"
          >
            Clear
          </button>
        )}
      </div>

      <form
        onSubmit={handleSubmit}
        className="card-editorial p-4 grid grid-cols-1 md:grid-cols-12 gap-3 items-center"
      >
        <div className="md:col-span-6 relative">
          <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder='Search product issue or feature (e.g. "overheating", "charging")'
            className="w-full pl-9 pr-3 py-2 text-xs rounded-md input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
          />
        </div>

        <select
          value={rating === null ? "" : String(rating)}
          onChange={(e) => {
            setPage(1);
            setRating(e.target.value === "" ? null : Number(e.target.value));
          }}
          className="md:col-span-3 rounded-md input-editorial px-2.5 py-2 text-xs"
        >
          <option value="">Any Star Rating</option>
          <option value="5">5 Stars</option>
          <option value="4">4 Stars</option>
          <option value="3">3 Stars</option>
          <option value="2">2 Stars</option>
          <option value="1">1 Star</option>
        </select>

        <div className="md:col-span-3 flex gap-2">
          <select
            value={fakeFilter}
            onChange={(e) => {
              setPage(1);
              setFakeFilter(e.target.value);
            }}
            className="flex-1 rounded-md input-editorial px-2.5 py-2 text-xs"
          >
            <option value="all">All Authenticity</option>
            <option value="authentic">Authentic Only</option>
            <option value="fake">Suspicious Only</option>
          </select>
          <button
            type="submit"
            className="px-3.5 py-2 rounded-md text-xs font-semibold bg-[#C2410C] text-[#FAF8F3] hover:bg-[#9A3412] btn-tactile cursor-pointer"
          >
            Search
          </button>
        </div>
      </form>

      {/* Deep Carbon Search-to-Batch Strip */}
      {data && data.items.length > 0 && (
        <div className="card-carbon p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="text-xs text-[#D6CEC0]">
            Matched{" "}
            <strong className="font-mono-tech text-[#FAF8F3]">
              {data.total.toLocaleString()}
            </strong>{" "}
            real buyer reviews
            {submittedQ && (
              <>
                {" "}
                for <span className="text-[#F59E0B] font-semibold">&ldquo;{submittedQ}&rdquo;</span>
              </>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleExportCsv}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold border border-white/20 text-[#FAF8F3] hover:bg-white/10 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5 text-[#F59E0B]" />
              Export Page CSV
            </button>
            {onSummarizeResults && (
              <button
                type="button"
                onClick={handleSummarizeInBatch}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] cursor-pointer"
              >
                <BarChart3 className="w-3.5 h-3.5" />
                Summarize Results in Batch
              </button>
            )}
          </div>
        </div>
      )}

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3, 4].map((k) => (
            <div key={k} className="card-editorial p-4 h-24 animate-pulse surface-well" />
          ))}
        </div>
      ) : data && data.items.length > 0 ? (
        <div className="space-y-3">
          {data.items.map((item) => (
            <div key={item.id} className="card-editorial p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono-tech">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-2 py-0.5 rounded surface-well border border-[var(--border)]">
                    {item.category}
                  </span>
                  <span className="font-semibold text-amber-700 dark:text-amber-400">
                    {Number(item.rating || 0).toFixed(1)}&#9733;
                  </span>
                  {item.is_fake_label === 1 && (
                    <span className="px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-900">
                      Suspicious Pattern
                    </span>
                  )}
                  {item.is_fake_label === 0 && (
                    <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900">
                      Authentic Review
                    </span>
                  )}
                </div>

                {onSendToCheck && (
                  <button
                    type="button"
                    onClick={() =>
                      onSendToCheck(
                        item.review_text,
                        item.rating ? Math.round(Number(item.rating)) : null
                      )
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-sans font-semibold border border-[var(--border)] hover:border-[#C2410C] text-[#C2410C] dark:text-[#EA580C] cursor-pointer"
                  >
                    Check This Review
                    <ArrowUpRight className="w-3 h-3" />
                  </button>
                )}
              </div>
              {item.product_title && (
                <div className="text-xs font-semibold text-[var(--text-primary)]">
                  {item.product_title}
                </div>
              )}
              <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                {item.review_text}
              </p>
            </div>
          ))}
        </div>
      ) : (
        <div className="card-editorial p-8 text-center text-xs text-[var(--text-muted)]">
          No customer reviews matched this filter. Try another issue keyword or reset the star filter.
        </div>
      )}

      {data && data.total > data.page_size && (
        <div className="flex items-center justify-between pt-1">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-[var(--border)] text-xs font-medium disabled:opacity-40 cursor-pointer"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
            Previous
          </button>
          <span className="text-xs font-mono-tech text-[var(--text-muted)]">
            Page {page} of {Math.ceil(data.total / data.page_size).toLocaleString()}
          </span>
          <button
            type="button"
            disabled={page * data.page_size >= data.total}
            onClick={() => setPage((p) => p + 1)}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-[var(--border)] text-xs font-medium disabled:opacity-40 cursor-pointer"
          >
            Next
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}
    </div>
  );
};
