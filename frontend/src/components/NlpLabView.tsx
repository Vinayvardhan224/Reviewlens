import React, { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  BookmarkCheck,
  BookmarkPlus,
  Check,
  ChevronDown,
  ChevronUp,
  ClipboardPaste,
  Copy,
  Cpu,
  GitBranch,
  Play,
  RotateCcw,
  Share2,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { analyzeDeep } from "../api";
import type { DeepAnalyzeResponse, SavedInsightItem } from "../types";
import { DependencyTreeSvg } from "./DependencyTreeSvg";
import {
  AnimatedNumber,
  BlurSplitText,
  ConfidenceRing,
  MagnetWrap,
  PipelineStepper,
  SpotlightCard,
} from "./AnimatedPrimitives";

interface Props {
  handoffReview?: { text: string; rating: number | null; nonce: number } | null;
  onSaveInsight?: (item: SavedInsightItem) => void;
  onToast?: (msg: string) => void;
}

const PRESETS = [
  {
    name: "Mixed Praise & Flaw",
    rating: 3,
    text: "The battery life and OLED screen are astonishingly good, but the camera autofocus is not reliable in low light and customer support was unhelpful.",
  },
  {
    name: "Hidden Sarcasm",
    rating: 1,
    text: "Oh wonderful! The battery dies in 2 hours and customer care hung up immediately. Best purchase ever!",
  },
  {
    name: "Early Failure",
    rating: 2,
    text: "I had to carry the charger everywhere because the laptop shut down before lunch, though the keyboard travel feels decent.",
  },
  {
    name: "Fake Hype Pattern",
    rating: 5,
    text: "GREAT PRODUCT!! MUST BUY NOW!! Amazing sound quality amazing sound quality works great best deal ever five stars highly recommended!!",
  },
];

function badgeStyle(label: string) {
  if (label === "POSITIVE") {
    return "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800";
  }
  if (label === "NEGATIVE") {
    return "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-800";
  }
  return "bg-stone-100 text-stone-700 border-stone-200 dark:bg-stone-800 dark:text-stone-300 dark:border-stone-700";
}

function friendlyModelInfo(rawName: string): { title: string; subtitle: string } {
  const low = rawName.toLowerCase();
  if (low.includes("roberta")) {
    return { title: "Deep Context AI", subtitle: "Sarcasm & clause flow" };
  }
  if (low.includes("vader")) {
    return { title: "Tone Lexicon", subtitle: "Keyword valence check" };
  }
  return { title: "Phrase Pattern Check", subtitle: "Consumer review phrasing" };
}

export const NlpLabView: React.FC<Props> = ({ handoffReview, onSaveInsight, onToast }) => {
  const [text, setText] = useState(PRESETS[0].text);
  const [rating, setRating] = useState<number | null>(PRESETS[0].rating);
  const [disabledIndices, setDisabledIndices] = useState<number[]>([]);
  const [result, setResult] = useState<DeepAnalyzeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showGrammar, setShowGrammar] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);
  const [copiedNotice, setCopiedNotice] = useState(false);
  const resultRef = useRef<HTMLDivElement | null>(null);

  const runAnalysis = async (
    nextText = text,
    nextRating = rating,
    nextDisabled = disabledIndices,
    scrollOnMobile = false
  ) => {
    setLoading(true);
    setError(null);
    setSavedNotice(false);
    try {
      const data = await analyzeDeep({
        text: nextText,
        rating: nextRating,
        category: "Auto",
        disabled_indices: nextDisabled,
      });
      setResult(data);
      if (scrollOnMobile && typeof window !== "undefined" && window.innerWidth < 768) {
        setTimeout(() => {
          resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 60);
      }
    } catch (e: any) {
      setError(e?.message || "Failed to analyze review.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (handoffReview?.text) {
      setText(handoffReview.text);
      setRating(handoffReview.rating);
      setDisabledIndices([]);
      runAnalysis(handoffReview.text, handoffReview.rating, []);
    } else {
      runAnalysis(PRESETS[0].text, PRESETS[0].rating, []);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [handoffReview?.nonce]);

  const handlePreset = (p: (typeof PRESETS)[number]) => {
    setText(p.text);
    setRating(p.rating);
    setDisabledIndices([]);
    runAnalysis(p.text, p.rating, []);
  };

  const toggleToken = (idx: number) => {
    const next = disabledIndices.includes(idx)
      ? disabledIndices.filter((i) => i !== idx)
      : [...disabledIndices, idx];
    setDisabledIndices(next);
    runAnalysis(text, rating, next);
  };

  const handleSaveCurrent = () => {
    if (!result || !onSaveInsight) return;
    onSaveInsight({
      id: `rev_${Date.now()}`,
      kind: "review",
      title: `${result.primary_verdict} (${Math.round(result.authenticity.fake_probability * 100)}% risk)`,
      subtitle: result.active_text.slice(0, 96),
      savedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      payload: { text: result.active_text, rating },
    });
    setSavedNotice(true);
    onToast?.("Review check saved to bookmarks");
  };

  const buildSummaryText = () => {
    if (!result) return "";
    const riskPct = Math.round(result.authenticity.fake_probability * 100);
    const clauses = result.clauses
      .slice(0, 4)
      .map((c) => `- [${c.label}] ${c.clause}`)
      .join("\n");
    return [
      `ReviewLens Check: ${result.primary_verdict}`,
      `Fake / Bot Risk: ${riskPct}% (${result.authenticity.verdict})`,
      rating !== null ? `Star Rating: ${rating}/5` : null,
      result.rating_mismatch ? `Alert: ${result.rating_mismatch}` : null,
      clauses ? `Key Clauses:\n${clauses}` : null,
    ]
      .filter(Boolean)
      .join("\n");
  };

  const handleCopySummary = async () => {
    const summary = buildSummaryText();
    if (!summary) return;
    try {
      await navigator.clipboard.writeText(summary);
      setCopiedNotice(true);
      onToast?.("Summary copied to clipboard");
      setTimeout(() => setCopiedNotice(false), 1800);
    } catch {
      onToast?.("Clipboard unavailable in this browser context");
    }
  };

  const handleShareSummary = async () => {
    const summary = buildSummaryText();
    if (!summary) return;
    try {
      if (typeof navigator !== "undefined" && typeof navigator.share === "function") {
        await navigator.share({ title: "ReviewLens Review Check", text: summary });
        return;
      }
      await navigator.clipboard.writeText(summary);
      onToast?.("Summary copied for sharing");
    } catch {
      // User dismissed share sheet or clipboard denied
    }
  };

  const handlePasteReview = async () => {
    try {
      const clip = await navigator.clipboard.readText();
      const trimmed = (clip || "").trim();
      if (!trimmed) {
        onToast?.("Clipboard is empty — copy a review first");
        return;
      }
      setText(trimmed);
      setDisabledIndices([]);
      runAnalysis(trimmed, rating, [], true);
      onToast?.("Pasted review & checked");
    } catch {
      onToast?.("Tap inside the box and paste directly (clipboard permission blocked)");
    }
  };

  const handleClearReview = () => {
    setText("");
    setDisabledIndices([]);
    setError(null);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <div className="text-xs font-mono-tech uppercase tracking-wider text-[#C2410C] dark:text-[#F59E0B] font-semibold">
            01 // Review Trust &amp; Sentiment Check
          </div>
          <h1 className="font-serif-editorial text-2xl md:text-3xl tracking-tight mt-0.5">
            <BlurSplitText text="Instant Review & Fake-Signal Check" staggerMs={28} />
          </h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Paste any review to verify authenticity, catch star-rating contradictions, extract feature pros/cons, and test how individual words shift the verdict.
          </p>
        </div>
      </div>

      {/* Input & Quick Examples */}
      <div className="card-editorial p-4 md:p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-[var(--text-muted)] mr-1">Examples:</span>
            {PRESETS.map((p) => (
              <button
                key={p.name}
                type="button"
                onClick={() => handlePreset(p)}
                className="px-2.5 py-1 rounded-md text-xs font-medium border border-[var(--border)] surface-well hover:border-stone-900 dark:hover:border-orange-400 transition-colors cursor-pointer"
              >
                {p.name}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={handlePasteReview}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] cursor-pointer"
            >
              <ClipboardPaste className="w-3.5 h-3.5 text-[#C2410C]" />
              Paste
            </button>
            {text.length > 0 && (
              <button
                type="button"
                onClick={handleClearReview}
                aria-label="Clear review text"
                className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium border border-[var(--border)] bg-[var(--surface)] hover:border-red-500 hover:text-red-600 cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
                Clear
              </button>
            )}
          </div>
        </div>

        <textarea
          rows={3}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setDisabledIndices([]);
          }}
          placeholder="Paste any customer review sentence or paragraph..."
          className="w-full rounded-lg input-editorial px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="text-xs font-medium text-[var(--text-secondary)] flex items-center gap-2">
            Star Rating Shown
            <select
              value={rating === null ? "" : String(rating)}
              onChange={(e) =>
                setRating(e.target.value === "" ? null : Number(e.target.value))
              }
              className="rounded-md input-editorial px-2.5 py-1.5 text-xs font-medium"
            >
              <option value="">Not specified</option>
              <option value="5">5.0 Stars</option>
              <option value="4">4.0 Stars</option>
              <option value="3">3.0 Stars</option>
              <option value="2">2.0 Stars</option>
              <option value="1">1.0 Star</option>
            </select>
          </label>

          <div className="flex flex-wrap items-center gap-2">
            {disabledIndices.length > 0 && (
              <button
                type="button"
                onClick={() => {
                  setDisabledIndices([]);
                  runAnalysis(text, rating, []);
                }}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-[var(--border)] surface-well hover:border-[#C2410C] cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Reset {disabledIndices.length} muted
              </button>
            )}
            {result && (
              <>
                <button
                  type="button"
                  onClick={handleCopySummary}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] cursor-pointer"
                >
                  {copiedNotice ? (
                    <>
                      <Check className="w-3.5 h-3.5 text-emerald-600" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="w-3.5 h-3.5" />
                      Copy
                    </>
                  )}
                </button>
                <button
                  type="button"
                  onClick={handleShareSummary}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] cursor-pointer"
                >
                  <Share2 className="w-3.5 h-3.5 text-[#C2410C]" />
                  Share
                </button>
              </>
            )}
            {result && onSaveInsight && (
              <button
                type="button"
                onClick={handleSaveCurrent}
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
                    Save Check
                  </>
                )}
              </button>
            )}
            <MagnetWrap>
              <button
                type="button"
                disabled={loading || !text.trim()}
                onClick={() => runAnalysis(text, rating, disabledIndices, true)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] btn-tactile disabled:opacity-50 cursor-pointer"
              >
                <Play className="w-3.5 h-3.5" />
                {loading ? "Checking..." : "Check Review"}
              </button>
            </MagnetWrap>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg border border-red-200 bg-red-50 text-red-700 text-xs">
          {error}
        </div>
      )}

      <PipelineStepper loading={loading} ready={Boolean(result)} />

      {result && (
        <motion.div
          ref={resultRef}
          key={result.active_text + result.disabled_count}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.2 }}
          className="space-y-5"
        >
          {/* Deep Carbon Executive Verdict Summary with React Bits Spotlight */}
          <SpotlightCard
            spotlightColor="rgba(245, 158, 11, 0.14)"
            radius={320}
            className="card-carbon p-5"
          >
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1">
              <div className="text-[11px] font-mono-tech uppercase tracking-wider text-[#F59E0B] font-semibold">
                Overall Review Summary
              </div>
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="font-serif-editorial text-2xl text-[#FAF8F3]">
                  {result.primary_verdict} Signal
                </span>
                <span className="px-2.5 py-0.5 rounded text-xs font-mono-tech font-semibold bg-white/10 text-[#FAF8F3] border border-white/15">
                  {result.authenticity.verdict} ({Math.round(result.authenticity.fake_probability * 100)}% bot risk)
                </span>
              </div>
              <p className="text-xs text-[#D6CEC0]">
                {result.clauses.length} feedback {result.clauses.length === 1 ? "part" : "parts"} scanned &middot;{" "}
                {Array.from(new Set(result.clauses.flatMap((c) => c.aspects))).length > 0
                  ? `Features: ${Array.from(new Set(result.clauses.flatMap((c) => c.aspects))).join(", ")}`
                  : "General product impression"}
              </p>
            </div>
            {result.top_drivers.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {result.top_drivers.slice(0, 4).map((d) => (
                  <span
                    key={d.idx}
                    className={`px-2 py-1 rounded text-[11px] font-mono-tech border ${
                      d.attribution >= 0
                        ? "bg-emerald-950/60 text-emerald-300 border-emerald-700"
                        : "bg-red-950/60 text-red-300 border-red-700"
                    }`}
                  >
                    {d.text} ({d.attribution >= 0 ? "+" : ""}{d.attribution.toFixed(2)})
                  </span>
                ))}
              </div>
            )}
            </div>
          </SpotlightCard>

          {/* Alerts: Rating Mismatch & Signal Disagreement */}
            {(result.rating_mismatch || result.disagreement) && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {result.rating_mismatch && (
                  <div className="p-3.5 rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-950/30 dark:border-amber-800 flex gap-3 items-start">
                    <AlertTriangle className="w-4 h-4 text-amber-700 dark:text-amber-400 shrink-0 mt-0.5" />
                    <div className="text-xs text-amber-900 dark:text-amber-200 leading-relaxed">
                      <div className="font-semibold mb-0.5">Star Rating vs Text Mismatch</div>
                      {result.rating_mismatch}
                    </div>
                  </div>
                )}
                {result.disagreement && (
                  <div className="p-3.5 rounded-lg border border-[var(--border)] border-l-4 border-l-[#C2410C] bg-[var(--surface)] flex gap-3 items-start">
                    <Cpu className="w-4 h-4 text-[#C2410C] dark:text-[#F59E0B] shrink-0 mt-0.5" />
                    <div className="text-xs text-[var(--text-secondary)] leading-relaxed">
                      <div className="font-semibold text-[var(--text-primary)] mb-0.5">Nuance / Sarcasm Signal</div>
                      AI Context Reader disagreed with simple keyword scoring — review likely relies on subtle wording or mixed contrast.
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* 3-Signal Consensus Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {result.models.map((m, mIdx) => {
                const confPct = Math.round(m.confidence * 100);
                const info = friendlyModelInfo(m.model);
                return (
                  <motion.div
                    key={m.model}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.25, delay: mIdx * 0.05 }}
                    whileHover={{ y: -2 }}
                    className="card-editorial p-4 flex flex-col justify-between gap-3 transition-shadow hover:shadow-xs"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <ConfidenceRing percent={confPct} label={m.label} />
                        <div>
                          <div className="text-xs font-semibold text-[var(--text-primary)]">
                            {info.title}
                          </div>
                          <div className="text-[11px] font-mono-tech text-[var(--text-muted)] mt-0.5">
                            {info.subtitle} &middot; <AnimatedNumber value={m.latency_ms} decimals={1} suffix=" ms" />
                          </div>
                        </div>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-mono-tech font-semibold border shrink-0 ${badgeStyle(
                          m.label
                        )}`}
                      >
                        {m.label}
                      </span>
                    </div>

                    <div className="space-y-1.5">
                      {(["positive", "neutral", "negative"] as const).map((cls) => {
                        const pct = Math.round((m.probs[cls] || 0) * 100);
                        const barColor =
                          cls === "positive"
                            ? "bg-emerald-600"
                            : cls === "negative"
                            ? "bg-red-600"
                            : "bg-stone-400";
                        return (
                          <div key={cls} className="flex items-center gap-2 text-[11px]">
                            <span className="w-14 capitalize text-[var(--text-muted)] font-mono-tech">{cls}</span>
                            <div className="flex-1 h-1.5 rounded-full bg-stone-200 dark:bg-stone-800 overflow-hidden">
                              <motion.div
                                className={`h-full ${barColor}`}
                                initial={{ width: 0 }}
                                animate={{ width: `${pct}%` }}
                                transition={{ duration: 0.35 }}
                              />
                            </div>
                            <span className="w-9 text-right font-mono-tech text-[var(--text-secondary)]">
                              {pct}%
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  </motion.div>
                );
              })}
            </div>

            {/* Word Sensitivity + Fake/Bot Trust Audit */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="card-editorial p-4 lg:col-span-7 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <SlidersHorizontal className="w-4 h-4 text-[#C2410C] dark:text-[#EA580C]" />
                    <h2 className="text-sm font-bold">
                      What-If Word Impact (Click Words to Test)
                    </h2>
                  </div>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    Tap any word to mute/unmute
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5 leading-relaxed">
                  {result.tokens.map((tok) => {
                    const posImp = tok.attribution > 0.015;
                    const negImp = tok.attribution < -0.015;
                    return (
                      <button
                        key={tok.idx}
                        type="button"
                        onClick={() => !tok.is_punct && toggleToken(tok.idx)}
                        disabled={tok.is_punct}
                        title={`Impact: ${tok.attribution >= 0 ? "+" : ""}${tok.attribution.toFixed(3)}`}
                        className={`px-2 py-1 rounded text-xs font-medium border transition-all ${
                          tok.is_punct
                            ? "border-transparent text-[var(--text-muted)] cursor-default px-0.5"
                            : tok.disabled
                            ? "line-through opacity-40 border-dashed border-stone-400 surface-well cursor-pointer"
                            : posImp
                            ? "bg-emerald-50 border-emerald-300 text-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200 dark:border-emerald-800 cursor-pointer hover:ring-1 hover:ring-emerald-500"
                            : negImp
                            ? "bg-red-50 border-red-300 text-red-900 dark:bg-red-950/50 dark:text-red-200 dark:border-red-800 cursor-pointer hover:ring-1 hover:ring-red-500"
                            : "surface-well border-[var(--border)] text-[var(--text-primary)] cursor-pointer hover:border-[#C2410C]"
                        }`}
                      >
                        {tok.text}
                      </button>
                    );
                  })}
                </div>

                {result.top_drivers.length > 0 && (
                  <div className="pt-2 border-t border-[var(--border)]">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                      Strongest Words Driving Verdict
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {result.top_drivers.slice(0, 6).map((d) => (
                        <div
                          key={d.idx}
                          className="flex items-center justify-between text-xs px-2.5 py-1.5 rounded surface-well border border-[var(--border)]"
                        >
                          <span className="font-mono-tech font-medium">{d.text}</span>
                          <span
                            className={`font-mono-tech font-semibold ${
                              d.attribution >= 0 ? "text-emerald-600" : "text-red-600"
                            }`}
                          >
                            {d.attribution >= 0 ? "+" : ""}
                            {d.attribution.toFixed(3)}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Authenticity & Bot Shield */}
              <div className="card-editorial p-4 lg:col-span-5 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-[#C2410C] dark:text-[#EA580C]" />
                    <h2 className="text-sm font-bold">Authenticity &amp; Bot Shield</h2>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded text-[11px] font-mono-tech font-semibold border ${
                      result.authenticity.fake_probability >= 0.55
                        ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/30 dark:text-red-300 dark:border-red-900"
                        : result.authenticity.fake_probability >= 0.35
                        ? "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/30 dark:text-amber-300 dark:border-amber-900"
                        : "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/30 dark:text-emerald-300 dark:border-emerald-900"
                    }`}
                  >
                    {Math.round(result.authenticity.fake_probability * 100)}% Risk
                  </span>
                </div>
                <div className="text-xs text-[var(--text-secondary)]">
                  Trust Rating: <span className="font-semibold text-[var(--text-primary)]">{result.authenticity.verdict}</span>
                </div>
                <div className="space-y-2 pt-1">
                  {result.authenticity.stylometry.map((st) => (
                    <div
                      key={st.key}
                      className="flex items-center justify-between text-xs py-1 border-b border-[var(--border)] last:border-0"
                    >
                      <div>
                        <div className="font-medium">{st.label}</div>
                        <div className="text-[10px] text-[var(--text-muted)]">{st.hint}</div>
                      </div>
                      <span className="font-mono-tech font-semibold">{st.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Feature Pros & Cons per Clause */}
            <div className="card-editorial p-4 space-y-3">
              <div className="flex items-center gap-2">
                <Activity className="w-4 h-4 text-[#C2410C] dark:text-[#EA580C]" />
                <h2 className="text-sm font-bold">Feature-by-Feature Pros &amp; Cons</h2>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {result.clauses.map((cl, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded-lg border border-[var(--border)] surface-well space-y-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-mono-tech text-[var(--text-muted)]">
                        Part {idx + 1}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded text-[10.5px] font-mono-tech font-semibold border ${badgeStyle(
                          cl.label
                        )}`}
                      >
                        {cl.label} ({cl.score >= 0 ? "+" : ""}
                        {cl.score.toFixed(2)})
                      </span>
                    </div>
                    <p className="text-xs italic text-[var(--text-primary)]">
                      &ldquo;{cl.clause}&rdquo;
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {cl.aspects.length > 0 ? (
                        cl.aspects.map((asp) => (
                          <span
                            key={asp}
                            className="px-2 py-0.5 rounded bg-[var(--surface)] border border-[var(--border)] text-[10.5px] font-medium"
                          >
                            {asp}
                          </span>
                        ))
                      ) : (
                        <span className="text-[10.5px] text-[var(--text-muted)]">
                          General product impression
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Collapsible Grammar Link Map */}
            <div className="card-editorial p-4 space-y-2">
              <button
                type="button"
                onClick={() => setShowGrammar((v) => !v)}
                className="w-full flex items-center justify-between gap-2 text-left cursor-pointer"
              >
                <div className="flex items-center gap-2">
                  <GitBranch className="w-4 h-4 text-[#1E40AF] dark:text-blue-400" />
                  <span className="text-sm font-bold">
                    Word Relationship &amp; Negation Map
                  </span>
                </div>
                <span className="inline-flex items-center gap-1 text-xs font-mono-tech text-[var(--text-muted)]">
                  {showGrammar ? "Hide map" : "Expand map"}
                  {showGrammar ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                </span>
              </button>
              {showGrammar && (
                <div className="pt-2">
                  <DependencyTreeSvg
                    nodes={result.dependency_graph.nodes}
                    arcs={result.dependency_graph.arcs}
                    triplets={result.dependency_graph.triplets}
                  />
                </div>
              )}
            </div>
          </motion.div>
        )}
    </div>
  );
};
