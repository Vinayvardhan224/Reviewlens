import React, { useEffect, useMemo, useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  BookmarkCheck,
  BookmarkPlus,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Layers,
  Link2,
  Printer,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  UploadCloud,
} from "lucide-react";
import { analyzeBatchReviews, fetchProductReviewsByLink, parseRawReviews, uploadCsvReviews } from "../api";
import type { BatchAnalysisResult, SavedInsightItem } from "../types";

const SAMPLE_BATCH: { text: string; rating: number }[] = [
  { rating: 5, text: "Battery easily lasts 36 hours on a single charge and ANC blocks out subway noise cleanly." },
  { rating: 4, text: "Super comfortable ear cushions for long flights, though Bluetooth multipoint drops occasionally." },
  { rating: 2, text: "Right hinge creaks after two weeks and support took forever to respond to my warranty email." },
  { rating: 5, text: "Fast USB-C charging gives hours of playback in 10 minutes. Crisp vocals and warm bass." },
  { rating: 1, text: "Stopped charging completely on day 19. Feels flimsy around the headband adjustment." },
  { rating: 5, text: "GREAT PRODUCT!! MUST BUY NOW!! Best deal ever five stars highly recommended!!" },
  { rating: 3, text: "Sound clarity is solid for podcasts, but call microphone picks up too much wind outdoors." },
  { rating: 4, text: "Build feels lightweight and sturdy. Case fits in a jacket pocket without bulk." },
  { rating: 2, text: "Overheats noticeably during fast charging and cable included is way too short." },
  { rating: 5, text: "Worth every dollar for studio editing and daily commuting. Battery backup is reliable." },
  { rating: 1, text: "Ear pads peel too quickly and left driver buzzes at high volume." },
  { rating: 4, text: "Easy pairing with laptop and phone. App equalizer lets you dial down heavy bass." },
];

function detectCsvColumns(headerLine: string): { textCol: string; ratingCol: string } {
  const cols = headerLine
    .split(",")
    .map((c) => c.replace(/^["'\s]+|["'\s]+$/g, ""))
    .filter(Boolean);
  const lowerMap = new Map(cols.map((c) => [c.toLowerCase(), c]));
  const textCandidates = ["text", "review_text", "review", "comment", "body", "content", "feedback"];
  const ratingCandidates = ["rating", "stars", "score", "star_rating"];
  const textCol =
    textCandidates.map((k) => lowerMap.get(k)).find(Boolean) || cols[0] || "text";
  const ratingCol =
    ratingCandidates.map((k) => lowerMap.get(k)).find(Boolean) || "";
  return { textCol, ratingCol };
}

interface BatchHandoff {
  label: string;
  reviews: { text: string; rating?: number | null; title?: string | null }[];
  nonce: number;
}

export const BatchInsightsView: React.FC<{
  handoffBatch?: BatchHandoff | null;
  onSaveInsight?: (item: SavedInsightItem) => void;
  onToast?: (msg: string) => void;
}> = ({ handoffBatch, onSaveInsight, onToast }) => {
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [mode, setMode] = useState<"csv" | "paste" | "link">("csv");
  const [linkInput, setLinkInput] = useState("");
  const [linkDomain, setLinkDomain] = useState("com");
  const [parseBadge, setParseBadge] = useState<string | null>(null);
  const [reviewFilter, setReviewFilter] = useState<"all" | "spam" | "negative" | "mismatch">("all");
  const [batchLabel, setBatchLabel] = useState("Custom Batch");
  const [savedNotice, setSavedNotice] = useState(false);
  const [lastSubmittedItems, setLastSubmittedItems] = useState<
    { text: string; rating?: number | null; title?: string | null }[]
  >([]);
  const [pasteText, setPasteText] = useState(
    SAMPLE_BATCH.slice(0, 5)
      .map((r) => `${r.rating}| ${r.text}`)
      .join("\n")
  );
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [textColumn, setTextColumn] = useState("text");
  const [ratingColumn, setRatingColumn] = useState("rating");
  const [result, setResult] = useState<BatchAnalysisResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFilePick = async (file: File | null) => {
    setSelectedFile(file);
    setError(null);
    if (!file) return;
    try {
      const slice = await file.slice(0, 4096).text();
      const firstLine = slice.split(/\r?\n/)[0] || "";
      if (firstLine.includes(",")) {
        const detected = detectCsvColumns(firstLine);
        setTextColumn(detected.textCol);
        setRatingColumn(detected.ratingCol);
      }
    } catch {
      // keep manual column defaults
    }
  };

  useEffect(() => {
    if (!handoffBatch?.reviews?.length) return;
    setMode("paste");
    setBatchLabel(handoffBatch.label || "Search Batch");
    setPasteText(
      handoffBatch.reviews
        .map((r) => (typeof r.rating === "number" ? `${Math.round(r.rating)}| ${r.text}` : r.text))
        .join("\n")
    );
    setLoading(true);
    setError(null);
    setSavedNotice(false);
    setLastSubmittedItems(handoffBatch.reviews);
    analyzeBatchReviews(handoffBatch.reviews)
      .then((res) => setResult(res))
      .catch((e) => setError(e?.message || "Batch analysis failed."))
      .finally(() => setLoading(false));
  }, [handoffBatch?.nonce, handoffBatch?.label, handoffBatch?.reviews]);

  const runCsvUpload = async () => {
    if (!selectedFile) {
      setError("Choose a .csv file first, or click 'Try 12-Review Sample'.");
      return;
    }
    setLoading(true);
    setError(null);
    setSavedNotice(false);
    setBatchLabel(selectedFile.name);
    try {
      const res = await uploadCsvReviews(selectedFile, textColumn.trim() || "text", ratingColumn);
      setResult(res);
      setLastSubmittedItems(
        res.reviews.map((r) => ({ text: r.original_text, rating: r.rating ?? null }))
      );
    } catch (e: any) {
      setError(e?.message || "Could not process CSV file.");
    } finally {
      setLoading(false);
    }
  };

  const runPasteBatch = async () => {
    if (!pasteText.trim()) {
      setError("Paste at least one review or copy-paste a store review section first.");
      return;
    }
    setLoading(true);
    setError(null);
    setSavedNotice(false);
    setParseBadge(null);
    try {
      const parsed = await parseRawReviews(pasteText);
      setResult(parsed.batch_result);
      setLastSubmittedItems(parsed.items);
      setBatchLabel(`Smart Paste (${parsed.parsed_count} reviews · ${parsed.detected_format})`);
      setParseBadge(`${parsed.detected_format}: ${parsed.parsed_count} reviews extracted`);
      onToast?.(`Extracted ${parsed.parsed_count} reviews (${parsed.detected_format})`);
    } catch (e: any) {
      setError(e?.message || "Smart paste analysis failed.");
    } finally {
      setLoading(false);
    }
  };

  const runLinkFetch = async () => {
    if (!linkInput.trim()) {
      setError("Paste an Amazon product URL or 10-character ASIN first.");
      return;
    }
    setLoading(true);
    setError(null);
    setSavedNotice(false);
    setParseBadge(null);
    try {
      const res = await fetchProductReviewsByLink({ url_or_asin: linkInput.trim(), domain: linkDomain });
      if (!res.success || !res.batch_result) {
        setError(res.message || "Could not fetch storefront reviews automatically. Try Smart Paste!");
        return;
      }
      setResult(res.batch_result);
      setLastSubmittedItems(res.items || []);
      setBatchLabel(`ASIN ${res.asin} (${res.parsed_count} live reviews)`);
      setParseBadge(`Live fetch ASIN ${res.asin}: ${res.parsed_count} reviews`);
      onToast?.(`Loaded ${res.parsed_count} live reviews for ASIN ${res.asin}`);
    } catch (e: any) {
      setError(e?.message || "Product link lookup failed.");
    } finally {
      setLoading(false);
    }
  };

  const runSampleBatch = async () => {
    setLoading(true);
    setError(null);
    setSavedNotice(false);
    setBatchLabel("Sample Product Batch (12 reviews)");
    setLastSubmittedItems(SAMPLE_BATCH);
    try {
      const res = await analyzeBatchReviews(SAMPLE_BATCH);
      setResult(res);
    } catch (e: any) {
      setError(e?.message || "Sample batch failed.");
    } finally {
      setLoading(false);
    }
  };

  const downloadMarkdownSummary = () => {
    if (!result) return;
    const exec = result.executive_summary;
    const lines = [
      "# ReviewLens Executive Summary",
      "",
      `- Reviews Analyzed: ${result.total_reviews}`,
      `- Genuine Reviews: ${result.valid_reviews} (Spam Flagged: ${result.spam_reviews})`,
      `- Customer Satisfaction (CSAT): ${exec.csat_score}%`,
      `- Net Sentiment Score: ${exec.net_sentiment_score}`,
      "",
      "## Strengths",
      ...exec.strengths.map((s) => `- ${s}`),
      "",
      "## Weaknesses",
      ...exec.weaknesses.map((w) => `- ${w}`),
      "",
      "## Actionable Recommendations",
      ...exec.actionable_recommendations.map(
        (rec) => `- [${rec.priority || "ACTION"}] ${rec.category || "Feature"}: ${rec.recommended_action || rec.title || ""}`
      ),
      "",
      "## Feature Scorecard",
      ...result.aspect_summaries.map(
        (a) => `- ${a.category}: NSS ${a.net_sentiment_score} (${a.total_mentions} mentions)`
      ),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "reviewlens-batch-report.md";
    a.click();
    URL.revokeObjectURL(url);
    onToast?.("Downloaded reviewlens-batch-report.md");
  };

  const exec = result?.executive_summary;

  const ratingStats = (() => {
    if (!result?.reviews?.length) return null;
    const ratedAll = result.reviews.filter((r) => typeof r.rating === "number");
    const validOnly = result.reviews.filter((r) => !r.spam.is_spam);
    const rawAvg = ratedAll.length
      ? ratedAll.reduce((s, r) => s + Number(r.rating || 0), 0) / ratedAll.length
      : null;
    const trueAvg = validOnly.length
      ? validOnly.reduce((s, r) => s + Number(r.predicted_rating || 0), 0) / validOnly.length
      : null;
    return { rawAvg, trueAvg };
  })();

  const filteredBatchReviews = (result?.reviews || []).filter((rv) => {
    if (reviewFilter === "spam") return rv.spam.is_spam;
    if (reviewFilter === "negative") return rv.sentiment.label === "NEGATIVE";
    if (reviewFilter === "mismatch") return rv.spam.has_mismatch;
    return true;
  });

  const emotionBreakdown = useMemo(() => {
    if (!result?.reviews?.length) return [];
    const counts = new Map<string, number>();
    for (const rv of result.reviews) {
      const em = (rv.sentiment.primary_emotion || "neutral").toLowerCase();
      counts.set(em, (counts.get(em) || 0) + 1);
    }
    const tot = Math.max(result.reviews.length, 1);
    return Array.from(counts.entries())
      .map(([emotion, count]) => ({ emotion, count, pct: Math.round((count / tot) * 100) }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 5);
  }, [result]);

  const handleSaveBatch = () => {
    if (!result || !exec || !onSaveInsight) return;
    const savedPayload =
      lastSubmittedItems.length > 0
        ? lastSubmittedItems
        : result.reviews.map((r) => ({ text: r.original_text, rating: r.rating ?? null }));
    onSaveInsight({
      id: `batch_${Date.now()}`,
      kind: "batch",
      title: `${batchLabel} — CSAT ${exec.csat_score}%`,
      subtitle: `${result.total_reviews} reviews (${result.spam_reviews} spam filtered) · NSS ${exec.net_sentiment_score >= 0 ? "+" : ""}${exec.net_sentiment_score}`,
      savedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      payload: { label: batchLabel, reviews: savedPayload },
    });
    setSavedNotice(true);
    onToast?.("Saved batch report to bookmarks");
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <div className="text-xs font-mono-tech uppercase tracking-wider text-[#C2410C] dark:text-[#F59E0B] font-semibold">
            04 // Bulk Review &amp; CSV Intelligence
          </div>
          <h1 className="font-serif-editorial text-2xl md:text-3xl tracking-tight mt-0.5">
            Batch Insights, SWOT &amp; Buyer Themes
          </h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Upload a customer review CSV or paste multiple reviews at once to filter fake hype, uncover feature winners, and export an executive summary.
          </p>
        </div>

        <button
          type="button"
          onClick={runSampleBatch}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold border border-[#C2410C]/40 bg-[#C2410C]/10 text-[#C2410C] dark:text-[#EA580C] hover:bg-[#C2410C]/20 cursor-pointer shrink-0"
        >
          <Sparkles className="w-3.5 h-3.5" />
          Try 12-Review Product Sample
        </button>
      </div>

      {/* Input Panel */}
      <div className="card-editorial p-4 md:p-5 space-y-4 no-print">
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border)] pb-3">
          <button
            type="button"
            onClick={() => setMode("csv")}
            className={`px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer transition-colors ${
              mode === "csv"
                ? "bg-[#C2410C] text-[#FAF8F3]"
                : "surface-well border border-[var(--border)] text-[var(--text-secondary)]"
            }`}
          >
            Upload CSV File
          </button>
          <button
            type="button"
            onClick={() => setMode("paste")}
            className={`px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer transition-colors ${
              mode === "paste"
                ? "bg-[#C2410C] text-[#FAF8F3]"
                : "surface-well border border-[var(--border)] text-[var(--text-secondary)]"
            }`}
          >
            Smart Store-Page Paste
          </button>
          <button
            type="button"
            onClick={() => setMode("link")}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer transition-colors ${
              mode === "link"
                ? "bg-[#C2410C] text-[#FAF8F3]"
                : "surface-well border border-[var(--border)] text-[var(--text-secondary)]"
            }`}
          >
            <Link2 className="w-3.5 h-3.5" />
            Product Link / ASIN
          </button>
        </div>

        {mode === "csv" ? (
          <div className="space-y-3">
            <div
              onClick={() => fileRef.current?.click()}
              className="rounded-lg border-2 border-dashed border-[var(--border)] hover:border-[#C2410C] p-6 text-center cursor-pointer transition-colors surface-well"
            >
              <UploadCloud className="w-6 h-6 text-[#C2410C] mx-auto mb-2" />
              <div className="text-xs font-semibold text-[var(--text-primary)]">
                {selectedFile ? selectedFile.name : "Click to choose a .csv review file"}
              </div>
              <div className="text-[11px] text-[var(--text-muted)] mt-1">
                Headers like <span className="font-mono-tech">text</span> / <span className="font-mono-tech">review_text</span> and optional <span className="font-mono-tech">rating</span> are auto-detected.
              </div>
              <input
                ref={fileRef}
                type="file"
                accept=".csv,text/csv"
                className="hidden"
                onChange={(e) => handleFilePick(e.target.files?.[0] || null)}
              />
            </div>

            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="flex flex-wrap gap-3">
                <label className="text-xs text-[var(--text-secondary)] space-y-1">
                  <span>Review Text Column</span>
                  <input
                    type="text"
                    value={textColumn}
                    onChange={(e) => setTextColumn(e.target.value)}
                    className="block w-40 rounded-md input-editorial px-2.5 py-1.5 text-xs font-mono-tech"
                  />
                </label>
                <label className="text-xs text-[var(--text-secondary)] space-y-1">
                  <span>Star Rating Column (optional)</span>
                  <input
                    type="text"
                    value={ratingColumn}
                    onChange={(e) => setRatingColumn(e.target.value)}
                    placeholder="rating"
                    className="block w-40 rounded-md input-editorial px-2.5 py-1.5 text-xs font-mono-tech"
                  />
                </label>
              </div>
              <button
                type="button"
                disabled={loading || !selectedFile}
                onClick={runCsvUpload}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] btn-tactile disabled:opacity-50 cursor-pointer"
              >
                <FileSpreadsheet className="w-3.5 h-3.5" />
                {loading ? "Analyzing CSV..." : "Analyze CSV"}
              </button>
            </div>
          </div>
        ) : mode === "paste" ? (
          <div className="space-y-3">
            <textarea
              rows={5}
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              placeholder="Paste raw copied Amazon/Flipkart review sections ('5.0 out of 5 stars', 'Verified Purchase', '4★ Certified Buyer') OR lines like '5| Great battery life!'"
              className="w-full rounded-lg input-editorial px-3.5 py-2.5 text-xs focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
            />
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--text-muted)]">
                <span>Supports raw Amazon/Flipkart copy-paste or <span className="font-mono-tech">1|</span>–<span className="font-mono-tech">5|</span> lines.</span>
                {parseBadge && (
                  <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800 font-mono-tech">
                    {parseBadge}
                  </span>
                )}
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={runPasteBatch}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] btn-tactile disabled:opacity-50 cursor-pointer"
              >
                {loading ? "Extracting & Analyzing..." : "Run Smart Batch Insights"}
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="flex flex-col sm:flex-row gap-2.5">
              <input
                type="text"
                value={linkInput}
                onChange={(e) => setLinkInput(e.target.value)}
                placeholder="Paste Amazon URL (amazon.com/dp/...) or 10-char ASIN (e.g. B09XS7JWHH)"
                className="flex-1 rounded-md input-editorial px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
              />
              <select
                value={linkDomain}
                onChange={(e) => setLinkDomain(e.target.value)}
                className="rounded-md input-editorial px-2.5 py-2 text-xs font-mono-tech"
              >
                <option value="com">amazon.com</option>
                <option value="in">amazon.in</option>
                <option value="co.uk">amazon.co.uk</option>
                <option value="de">amazon.de</option>
                <option value="ca">amazon.ca</option>
              </select>
              <button
                type="button"
                disabled={loading}
                onClick={runLinkFetch}
                className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] btn-tactile disabled:opacity-50 cursor-pointer shrink-0"
              >
                <Link2 className="w-3.5 h-3.5" />
                {loading ? "Fetching..." : "Fetch & Analyze"}
              </button>
            </div>
            <p className="text-[11px] text-[var(--text-muted)]">
              Note: If Amazon shows an anti-bot CAPTCHA on your network, copy the product&apos;s review section in your browser and switch to <strong>Smart Store-Page Paste</strong> (or click your Chrome Extension).
            </p>
          </div>
        )}
      </div>

      {error && (
        <div className="p-3 rounded-lg border border-red-200 bg-red-50 text-red-700 text-xs dark:bg-red-950/30 dark:border-red-900 dark:text-red-300">
          {error}
        </div>
      )}

      {result && exec && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-5"
        >
          {/* KPI Strip + Save & Export */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Batch Intelligence Summary &middot; <span className="text-[#C2410C] dark:text-[#F59E0B]">{batchLabel}</span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {onSaveInsight && (
                <button
                  type="button"
                  onClick={handleSaveBatch}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] cursor-pointer no-print"
                >
                  {savedNotice ? (
                    <>
                      <BookmarkCheck className="w-3.5 h-3.5 text-emerald-600" />
                      Saved
                    </>
                  ) : (
                    <>
                      <BookmarkPlus className="w-3.5 h-3.5 text-[#C2410C]" />
                      Save Batch
                    </>
                  )}
                </button>
              )}
              <button
                type="button"
                onClick={downloadMarkdownSummary}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] cursor-pointer no-print"
              >
                <Download className="w-3.5 h-3.5 text-[#C2410C]" />
                Download Report (.md)
              </button>
              <button
                type="button"
                onClick={() => window.print()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold border border-transparent bg-[#171614] text-[#FAF8F3] hover:bg-[#C2410C] dark:bg-[#C2410C] cursor-pointer no-print"
              >
                <Printer className="w-3.5 h-3.5" />
                Save PDF / Print
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="card-editorial p-4">
              <div className="text-[11px] font-mono-tech text-[var(--text-muted)]">Reviews Checked</div>
              <div className="text-xl font-bold font-mono-tech mt-1">{result.total_reviews.toLocaleString()}</div>
              <div className="text-[11px] text-[var(--text-secondary)] mt-0.5">Total batch items</div>
            </div>
            <div className="card-editorial p-4">
              <div className="text-[11px] font-mono-tech text-[var(--text-muted)]">Customer Satisfaction</div>
              <div className="text-xl font-bold font-mono-tech text-emerald-700 dark:text-emerald-400 mt-1">
                {exec.csat_score}%
              </div>
              <div className="text-[11px] text-[var(--text-secondary)] mt-0.5">Estimated CSAT index</div>
            </div>
            <div className="card-editorial p-4">
              <div className="text-[11px] font-mono-tech text-[var(--text-muted)]">Net Sentiment Score</div>
              <div className={`text-xl font-bold font-mono-tech mt-1 ${exec.net_sentiment_score >= 0 ? "text-[#C2410C]" : "text-red-600"}`}>
                {exec.net_sentiment_score >= 0 ? "+" : ""}{exec.net_sentiment_score}
              </div>
              <div className="text-[11px] text-[var(--text-secondary)] mt-0.5">% Positive minus % Negative</div>
            </div>
            <div className="card-editorial p-4">
              <div className="text-[11px] font-mono-tech text-[var(--text-muted)]">Spam Filtered</div>
              <div className="text-xl font-bold font-mono-tech text-amber-700 dark:text-amber-400 mt-1">
                {result.spam_reviews}
              </div>
              <div className="text-[11px] text-[var(--text-secondary)] mt-0.5">
                {result.valid_reviews} authentic kept
              </div>
            </div>
          </div>

          {/* Animated Sentiment Split Bar & True vs Raw Rating */}
          <div className="card-editorial p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-bold">Sentiment Breakdown Across Valid Reviews</span>
              {ratingStats?.trueAvg !== null && ratingStats?.trueAvg !== undefined && (
                <span className="font-mono-tech text-[11px] text-[var(--text-secondary)]">
                  Spam-Adjusted Rating:{" "}
                  <strong className="text-[#C2410C] dark:text-[#F59E0B]">
                    {ratingStats.trueAvg.toFixed(2)}&#9733;
                  </strong>
                  {ratingStats.rawAvg !== null && ` (Raw ${ratingStats.rawAvg.toFixed(2)}★)`}
                </span>
              )}
            </div>
            <div className="h-3 rounded-full bg-stone-200 dark:bg-stone-800 overflow-hidden flex">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${result.overall_sentiment_percentages?.POSITIVE || 0}%` }}
                transition={{ duration: 0.4 }}
                className="bg-emerald-600 h-full"
              />
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${result.overall_sentiment_percentages?.NEUTRAL || 0}%` }}
                transition={{ duration: 0.4, delay: 0.05 }}
                className="bg-stone-400 dark:bg-stone-600 h-full"
              />
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${result.overall_sentiment_percentages?.NEGATIVE || 0}%` }}
                transition={{ duration: 0.4, delay: 0.1 }}
                className="bg-red-600 h-full"
              />
            </div>
            <div className="flex flex-wrap gap-4 text-[11px] font-mono-tech text-[var(--text-muted)]">
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-emerald-600" />
                Positive {result.overall_sentiment_percentages?.POSITIVE ?? 0}%
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-stone-400" />
                Neutral {result.overall_sentiment_percentages?.NEUTRAL ?? 0}%
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-red-600" />
                Negative {result.overall_sentiment_percentages?.NEGATIVE ?? 0}%
              </span>
            </div>

            {emotionBreakdown.length > 0 && (
              <div className="pt-3 border-t border-[var(--border)] space-y-2">
                <div className="text-[11px] font-mono-tech uppercase tracking-wider text-[var(--text-muted)]">
                  Customer Tone &amp; Emotion Mix
                </div>
                <div
                  className={`grid grid-cols-1 sm:grid-cols-2 ${
                    emotionBreakdown.length === 4
                      ? "lg:grid-cols-4"
                      : emotionBreakdown.length === 2
                      ? "lg:grid-cols-2"
                      : "lg:grid-cols-3"
                  } gap-2.5`}
                >
                  {emotionBreakdown.map((em) => (
                    <div key={em.emotion} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="capitalize font-medium">{em.emotion}</span>
                        <span className="font-mono-tech text-[11px] text-[var(--text-muted)]">
                          {em.count} ({em.pct}%)
                        </span>
                      </div>
                      <div className="h-1.5 rounded-full bg-stone-200 dark:bg-stone-800 overflow-hidden">
                        <motion.div
                          initial={{ width: 0 }}
                          animate={{ width: `${Math.max(em.pct, 4)}%` }}
                          transition={{ duration: 0.35 }}
                          className="h-full bg-[#C2410C] dark:bg-[#F59E0B] rounded-full"
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* SWOT Intelligence Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="card-editorial p-4 space-y-2 border-l-4 border-l-emerald-600">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                <CheckCircle2 className="w-4 h-4" />
                Top Strengths
              </div>
              <ul className="space-y-1.5 text-xs text-[var(--text-secondary)]">
                {exec.strengths.map((s, idx) => (
                  <li key={idx}>&bull; {s}</li>
                ))}
              </ul>
            </div>

            <div className="card-editorial p-4 space-y-2 border-l-4 border-l-red-600">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-red-700 dark:text-red-400">
                <AlertTriangle className="w-4 h-4" />
                Key Weaknesses
              </div>
              <ul className="space-y-1.5 text-xs text-[var(--text-secondary)]">
                {exec.weaknesses.map((w, idx) => (
                  <li key={idx}>&bull; {w}</li>
                ))}
              </ul>
            </div>

            <div className="card-editorial p-4 space-y-2 border-l-4 border-l-[#1E40AF]">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#1E40AF] dark:text-blue-400">
                <Layers className="w-4 h-4" />
                Growth Opportunities
              </div>
              <ul className="space-y-1.5 text-xs text-[var(--text-secondary)]">
                {exec.opportunities.map((o, idx) => (
                  <li key={idx}>&bull; {o}</li>
                ))}
              </ul>
            </div>

            <div className="card-editorial p-4 space-y-2 border-l-4 border-l-amber-600">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-amber-700 dark:text-amber-400">
                <ShieldAlert className="w-4 h-4" />
                Risk Threats
              </div>
              <ul className="space-y-1.5 text-xs text-[var(--text-secondary)]">
                {exec.threats.map((t, idx) => (
                  <li key={idx}>&bull; {t}</li>
                ))}
              </ul>
            </div>
          </div>

          {/* Recommendations + Aspect Scorecard */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="card-editorial p-4 lg:col-span-6 space-y-3">
              <h2 className="text-sm font-bold">Priority Action Plan</h2>
              {exec.actionable_recommendations.length > 0 ? (
                <div className="space-y-2.5">
                  {exec.actionable_recommendations.slice(0, 5).map((rec, i) => (
                    <div key={i} className="p-3 rounded-lg surface-well border border-[var(--border)] space-y-1 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-[var(--text-primary)]">
                          {rec.title || rec.category}
                        </span>
                        <span className="px-2 py-0.5 rounded font-mono-tech text-[10px] font-semibold bg-[#C2410C]/15 text-[#C2410C] dark:text-[#EA580C]">
                          {rec.priority || "ACTION"}
                        </span>
                      </div>
                      <p className="text-[var(--text-secondary)] leading-relaxed">
                        {rec.recommended_action}
                      </p>
                      {rec.responsible_team && (
                        <div className="text-[10.5px] font-mono-tech text-[var(--text-muted)]">
                          Owner: {rec.responsible_team}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-[var(--text-muted)]">
                  No urgent negative aspect complaints found in this batch.
                </p>
              )}
            </div>

            <div className="card-editorial p-4 lg:col-span-6 space-y-3">
              <h2 className="text-sm font-bold">Feature Health Scorecard</h2>
              {result.aspect_summaries.length > 0 ? (
                <div className="space-y-2.5">
                  {result.aspect_summaries.map((asp) => (
                    <div key={asp.category} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold">{asp.category}</span>
                        <span className="font-mono-tech text-[11px]">
                          {asp.net_sentiment_score >= 0 ? "+" : ""}
                          {asp.net_sentiment_score} NSS ({asp.total_mentions} mentions)
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-stone-200 dark:bg-stone-800 overflow-hidden flex">
                        <div
                          className="bg-emerald-600 h-full"
                          style={{ width: `${(asp.positive_mentions / Math.max(asp.total_mentions, 1)) * 100}%` }}
                        />
                        <div
                          className="bg-stone-400 dark:bg-stone-600 h-full"
                          style={{ width: `${(asp.neutral_mentions / Math.max(asp.total_mentions, 1)) * 100}%` }}
                        />
                        <div
                          className="bg-red-600 h-full"
                          style={{ width: `${(asp.negative_mentions / Math.max(asp.total_mentions, 1)) * 100}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-[var(--text-muted)]">No specific product features matched.</p>
              )}
            </div>
          </div>

          {/* Praise vs Complaint Drivers & Customer Themes */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="card-editorial p-4 space-y-3">
              <div className="flex items-center gap-2 text-sm font-bold">
                <ThumbsUp className="w-4 h-4 text-emerald-600" />
                Top Praised Highlights
              </div>
              <div className="flex flex-wrap gap-1.5">
                {result.top_positive_keywords.slice(0, 10).map((kw, i) => (
                  <span
                    key={i}
                    className="px-2.5 py-1 rounded-full text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/30 dark:text-emerald-300 dark:border-emerald-900"
                  >
                    {kw.term}
                  </span>
                ))}
              </div>
            </div>

            <div className="card-editorial p-4 space-y-3">
              <div className="flex items-center gap-2 text-sm font-bold">
                <ThumbsDown className="w-4 h-4 text-red-600" />
                Recurring Complaint Phrases
              </div>
              <div className="flex flex-wrap gap-1.5">
                {result.top_negative_keywords.slice(0, 10).map((kw, i) => (
                  <span
                    key={i}
                    className="px-2.5 py-1 rounded-full text-xs bg-red-50 text-red-800 border border-red-200 dark:bg-red-950/30 dark:text-red-300 dark:border-red-900"
                  >
                    {kw.term}
                  </span>
                ))}
              </div>
            </div>
          </div>

          {/* Per-Review Audit Explorer */}
          {result.reviews.length > 0 && (
            <div className="card-editorial p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold">Individual Review Audit</h2>
                <div className="flex flex-wrap gap-1.5">
                  {(
                    [
                      { id: "all", label: `All (${result.reviews.length})` },
                      { id: "spam", label: `Spam (${result.reviews.filter((r) => r.spam.is_spam).length})` },
                      { id: "negative", label: `Complaints (${result.reviews.filter((r) => r.sentiment.label === "NEGATIVE").length})` },
                      { id: "mismatch", label: `Mismatch (${result.reviews.filter((r) => r.spam.has_mismatch).length})` },
                    ] as const
                  ).map((f) => (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => setReviewFilter(f.id)}
                      className={`px-2.5 py-1 rounded-md text-[11px] font-medium border cursor-pointer ${
                        reviewFilter === f.id
                          ? "bg-[#C2410C] text-[#FAF8F3] border-[#C2410C]"
                          : "border-[var(--border)] surface-well"
                      }`}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                {filteredBatchReviews.length === 0 ? (
                  <div className="p-4 text-center text-xs text-[var(--text-muted)]">
                    No items in this filter.
                  </div>
                ) : (
                  filteredBatchReviews.slice(0, 40).map((rv, idx) => (
                    <div
                      key={rv.id || idx}
                      className="p-3 rounded-lg surface-well border border-[var(--border)] text-xs space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 font-mono-tech text-[10.5px]">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`px-2 py-0.5 rounded font-semibold border ${
                              rv.sentiment.label === "POSITIVE"
                                ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/30 dark:text-emerald-300 dark:border-emerald-900"
                                : rv.sentiment.label === "NEGATIVE"
                                ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/30 dark:text-red-300 dark:border-red-900"
                                : "surface-well border-[var(--border)]"
                            }`}
                          >
                            {rv.sentiment.label}
                          </span>
                          {rv.sentiment.primary_emotion && (
                            <span className="px-2 py-0.5 rounded bg-[var(--surface)] border border-[var(--border)] capitalize">
                              {rv.sentiment.primary_emotion}
                            </span>
                          )}
                          {rv.spam.is_spam && (
                            <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-900 border border-amber-300 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800">
                              Spam Flagged
                            </span>
                          )}
                          {rv.spam.has_mismatch && (
                            <span className="px-2 py-0.5 rounded bg-red-100 text-red-800 border border-red-200">
                              Star Mismatch
                            </span>
                          )}
                        </div>
                        <span className="text-[var(--text-muted)]">
                          {typeof rv.rating === "number" ? `${rv.rating.toFixed(1)}★ given → ` : ""}
                          Est. {rv.predicted_rating.toFixed(1)}★
                        </span>
                      </div>
                      <p className="text-[var(--text-primary)] leading-relaxed">
                        {rv.original_text}
                      </p>
                      {(rv.detected_aspects.length > 0 || rv.spam.reasons.length > 0) && (
                        <div className="flex flex-wrap gap-1.5 text-[10px]">
                          {rv.detected_aspects.map((a) => (
                            <span key={a} className="px-1.5 py-0.5 rounded bg-[var(--surface)] border border-[var(--border)]">
                              {a}
                            </span>
                          ))}
                          {rv.spam.reasons.map((rs, rIdx) => (
                            <span key={rIdx} className="text-amber-700 dark:text-amber-400">
                              &bull; {rs}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </motion.div>
      )}
    </div>
  );
};
