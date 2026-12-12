import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Bookmark,
  Download,
  FileSpreadsheet,
  Grid2x2,
  LogOut,
  Moon,
  QrCode,
  Scale,
  Search,
  ShieldCheck,
  Smartphone,
  Sun,
  Trash2,
  X,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { fetchAuthCapabilities, fetchOverview } from "./api";
import type { AuthCapabilities, AuthUser, OverviewResponse, SavedInsightItem, ViewTab } from "./types";
import { AuthGateView } from "./components/AuthGateView";
import { NlpLabView } from "./components/NlpLabView";
import { CatalogView } from "./components/CatalogView";
import { CorpusView } from "./components/CorpusView";
import { CompareView } from "./components/CompareView";
import { BatchInsightsView } from "./components/BatchInsightsView";

const TABS: { id: ViewTab; label: string; shortLabel: string; icon: typeof ShieldCheck }[] = [
  { id: "lab", label: "Review Check", shortLabel: "Check", icon: ShieldCheck },
  { id: "catalog", label: "Products", shortLabel: "Products", icon: Grid2x2 },
  { id: "compare", label: "Compare", shortLabel: "Compare", icon: Scale },
  { id: "batch", label: "Batch & CSV", shortLabel: "Batch", icon: FileSpreadsheet },
  { id: "corpus", label: "Review Search", shortLabel: "Search", icon: Search },
];

const USER_STORAGE_KEY = "reviewlens_v2_user";
const SAVED_STORAGE_KEY = "reviewlens_v2_saved";

export function App() {
  const [user, setUser] = useState<AuthUser | null>(() => {
    try {
      const saved = localStorage.getItem(USER_STORAGE_KEY);
      return saved ? (JSON.parse(saved) as AuthUser) : null;
    } catch {
      return null;
    }
  });
  const [tab, setTab] = useState<ViewTab>("lab");
  const [dark, setDark] = useState(false);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [showQr, setShowQr] = useState(false);
  const [showSaved, setShowSaved] = useState(false);
  const [savedItems, setSavedItems] = useState<SavedInsightItem[]>(() => {
    try {
      const raw = localStorage.getItem(SAVED_STORAGE_KEY);
      return raw ? (JSON.parse(raw) as SavedInsightItem[]) : [];
    } catch {
      return [];
    }
  });
  const [handoffReview, setHandoffReview] = useState<{
    text: string;
    rating: number | null;
    nonce: number;
  } | null>(null);
  const [handoffBatch, setHandoffBatch] = useState<{
    label: string;
    reviews: { text: string; rating?: number | null; title?: string | null }[];
    nonce: number;
  } | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [caps, setCaps] = useState<AuthCapabilities | null>(null);
  const [installPrompt, setInstallPrompt] = useState<any>(null);

  const showToast = (msg: string) => {
    setToastMsg(msg);
    setTimeout(() => {
      setToastMsg((cur) => (cur === msg ? null : cur));
    }, 2600);
  };

  useEffect(() => {
    fetchOverview()
      .then(setOverview)
      .catch(() => setOverview(null));
    fetchAuthCapabilities()
      .then(setCaps)
      .catch(() => null);

    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e);
    };
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    return () => window.removeEventListener("beforeinstallprompt", onBeforeInstall);
  }, []);

  const handleInstallPwa = async () => {
    if (!installPrompt) return;
    try {
      await installPrompt.prompt();
      setInstallPrompt(null);
      showToast("ReviewLens install prompt opened");
    } catch {
      // ignore dismissed prompt
    }
  };

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  const handleAuthenticated = (u: AuthUser) => {
    setUser(u);
    try {
      localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(u));
    } catch {
      // ignore storage errors
    }
  };

  const handleLogout = () => {
    setUser(null);
    try {
      localStorage.removeItem(USER_STORAGE_KEY);
    } catch {
      // ignore
    }
  };

  const saveInsight = (item: SavedInsightItem) => {
    setSavedItems((prev) => {
      const next = [item, ...prev].slice(0, 20);
      try {
        localStorage.setItem(SAVED_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const removeSavedInsight = (id: string) => {
    setSavedItems((prev) => {
      const next = prev.filter((x) => x.id !== id);
      try {
        localStorage.setItem(SAVED_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  const handleOpenSaved = (item: SavedInsightItem) => {
    setShowSaved(false);
    if (item.kind === "review") {
      setHandoffReview({
        text: String(item.payload.text || ""),
        rating: typeof item.payload.rating === "number" ? item.payload.rating : null,
        nonce: Date.now(),
      });
      setTab("lab");
    } else if (item.kind === "compare" && Array.isArray(item.payload.productIds)) {
      setCompareIds(item.payload.productIds.map(String));
      setTab("compare");
    } else if (item.kind === "batch" && Array.isArray(item.payload.reviews)) {
      setHandoffBatch({
        label: String(item.payload.label || "Saved Batch"),
        reviews: item.payload.reviews,
        nonce: Date.now(),
      });
      setTab("batch");
    }
  };

  const toggleCompare = (pid: string) => {
    setCompareIds((prev) => {
      if (prev.includes(pid)) return prev.filter((x) => x !== pid);
      if (prev.length >= 3) return [...prev.slice(1), pid];
      return [...prev, pid];
    });
  };

  if (!user) {
    return (
      <AuthGateView
        dark={dark}
        onToggleDark={() => setDark((d) => !d)}
        overview={overview}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  const totalReviews = overview?.corpus?.total_reviews;
  const mobileQrUrl =
    caps?.lan_urls?.[0] ||
    (typeof window !== "undefined" ? window.location.origin : "http://localhost:8000");

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.25 }}
      className="min-h-screen flex flex-col pb-20 lg:pb-10"
    >
      {/* Top Sticky Swiss Editorial Header */}
      <header className="sticky top-0 z-40 h-14 border-b surface-chrome backdrop-blur-sm">
        <div className="w-full max-w-7xl mx-auto h-full px-4 md:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-4 lg:gap-6 min-w-0 flex-1">
            <div className="flex items-center gap-2.5 shrink-0">
              <div className="w-7 h-7 rounded-md bg-[#C2410C] text-[#FAF8F3] font-mono-tech font-bold text-xs flex items-center justify-center">
                RL
              </div>
              <div className="leading-tight">
                <div className="font-serif-editorial text-lg tracking-tight leading-none">ReviewLens</div>
                <div className="text-[10px] font-mono-tech text-[var(--text-muted)] hidden sm:block">
                  Signal Intelligence
                </div>
              </div>
            </div>

            {/* Desktop Navigation (switches cleanly to bottom dock below 1024px / split-screen) */}
            <nav className="hidden lg:flex items-center gap-0.5 xl:gap-1 min-w-0">
              {TABS.map((t) => {
                const Icon = t.icon;
                const active = tab === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTab(t.id)}
                    className={`relative px-2.5 lg:px-3 py-1.5 rounded-md text-xs font-semibold inline-flex items-center gap-1.5 whitespace-nowrap cursor-pointer transition-colors ${
                      active
                        ? "text-[#C2410C] dark:text-[#EA580C]"
                        : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    <span>{t.label}</span>
                    {t.id === "compare" && compareIds.length > 0 && (
                      <span className="px-1.5 py-0.2 rounded-full bg-[#C2410C] text-[#FAF8F3] text-[10px] font-mono-tech">
                        {compareIds.length}
                      </span>
                    )}
                    {active && (
                      <motion.div
                        layoutId="nav-pill"
                        transition={{ type: "spring", stiffness: 420, damping: 32 }}
                        className="absolute inset-x-1 -bottom-[11px] h-[2px] bg-[#C2410C] dark:bg-[#EA580C]"
                      />
                    )}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {typeof totalReviews === "number" && totalReviews > 0 && (
              <span className="hidden xl:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-mono-tech surface-well border text-[var(--text-secondary)]">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-600" />
                {totalReviews.toLocaleString()}+ reviews
              </span>
            )}
            {installPrompt && (
              <button
                type="button"
                onClick={handleInstallPwa}
                title="Install ReviewLens App"
                className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-semibold bg-[#C2410C] text-[#FAF8F3] hover:bg-[#9A3412] cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                Install App
              </button>
            )}
            <button
              type="button"
              onClick={() => setShowSaved(true)}
              aria-label="Saved Checks and Comparisons"
              title="Saved Checks & Comparisons"
              className="relative p-2 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] cursor-pointer"
            >
              <Bookmark className="w-4 h-4" />
              {savedItems.length > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#C2410C] text-[#FAF8F3] text-[9px] font-mono-tech font-bold flex items-center justify-center">
                  {savedItems.length}
                </span>
              )}
            </button>
            <button
              type="button"
              onClick={() => setShowQr(true)}
              aria-label="Open on Phone QR"
              title="Open on Mobile Phone (QR)"
              className="p-2 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] cursor-pointer"
            >
              <QrCode className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => setDark((d) => !d)}
              aria-label="Toggle Light or Dark Theme"
              className="p-2 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] cursor-pointer"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <button
              type="button"
              onClick={handleLogout}
              title={`Signed in as ${user.display_name} (${user.tier}) — Click to switch account / show login`}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] text-xs font-medium cursor-pointer"
            >
              <span className="max-w-24 truncate hidden sm:inline">{user.display_name}</span>
              <LogOut className="w-3.5 h-3.5 text-[var(--text-muted)]" />
            </button>
          </div>
        </div>
      </header>

      {/* Main Content with Instant Reliable View Transition */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 md:px-6 py-5 md:py-7">
        <motion.div
          key={tab}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.16 }}
        >
          {tab === "lab" && (
            <NlpLabView
              handoffReview={handoffReview}
              onSaveInsight={saveInsight}
              onToast={showToast}
            />
          )}
          {tab === "catalog" && (
            <CatalogView
              compareIds={compareIds}
              onToggleCompare={toggleCompare}
              onGoCompare={() => setTab("compare")}
              onToast={showToast}
            />
          )}
          {tab === "compare" && (
            <CompareView
              compareIds={compareIds}
              onSetCompareIds={setCompareIds}
              onSaveInsight={saveInsight}
              onToast={showToast}
            />
          )}
          {tab === "batch" && (
            <BatchInsightsView
              handoffBatch={handoffBatch}
              onSaveInsight={saveInsight}
              onToast={showToast}
            />
          )}
          {tab === "corpus" && (
            <CorpusView
              onSendToCheck={(rvText, rvRating) => {
                setHandoffReview({ text: rvText, rating: rvRating, nonce: Date.now() });
                setTab("lab");
              }}
              onSummarizeResults={(reviews, label) => {
                setHandoffBatch({ label, reviews, nonce: Date.now() });
                setTab("batch");
              }}
              onToast={showToast}
            />
          )}
        </motion.div>
      </main>

      {/* Toast Feedback Banner */}
      <AnimatePresence>
        {toastMsg && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            className="fixed bottom-16 md:bottom-6 right-4 z-50 px-3.5 py-2 rounded-lg bg-[#171614] text-[#FAF8F3] border border-[#C2410C] text-xs font-medium shadow-md"
          >
            {toastMsg}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Mobile & Tablet/Split-Screen Bottom Dock Navigation */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-40 border-t surface-chrome backdrop-blur-sm pb-safe">
        <div className="grid grid-cols-5 h-14">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`relative flex flex-col items-center justify-center gap-0.5 text-[10px] font-semibold cursor-pointer ${
                  active
                    ? "text-[#C2410C] dark:text-[#EA580C]"
                    : "text-[var(--text-muted)]"
                }`}
              >
                {active && (
                  <motion.div
                    layoutId="mobile-tab-pill"
                    className="absolute top-0 inset-x-3 h-[2px] bg-[#C2410C] dark:bg-[#EA580C] rounded-full"
                    transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  />
                )}
                <Icon className="w-4 h-4" />
                <span>{t.shortLabel}</span>
              </button>
            );
          })}
        </div>
      </nav>

      {/* Phone QR Share Modal */}
      <AnimatePresence>
        {showQr && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 bg-stone-950/60 backdrop-blur-xs flex items-center justify-center p-4"
          >
            <motion.div
              initial={{ scale: 0.94, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.94, opacity: 0 }}
              className="card-editorial w-full max-w-sm p-5 space-y-4"
            >
              <div className="flex items-center justify-between border-b border-[var(--border)] pb-2.5">
                <div className="flex items-center gap-2 shrink-0">
                  <Smartphone className="w-4 h-4 text-[#C2410C]" />
                  <h2 className="text-sm font-bold">Open ReviewLens on Phone</h2>
                </div>
                <button
                  type="button"
                  onClick={() => setShowQr(false)}
                  className="p-1 rounded border border-[var(--border)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div className="flex justify-center p-4 bg-white rounded-lg border border-[var(--border)]">
                <QRCodeSVG value={mobileQrUrl} size={168} level="M" />
              </div>
              <div className="text-xs text-[var(--text-secondary)] space-y-2 text-center">
                <div className="font-mono-tech font-semibold text-[var(--text-primary)] break-all">
                  {mobileQrUrl}
                </div>
                <p className="text-[11px]">
                  Connect phone &amp; laptop on the same hotspot or Wi-Fi and scan with your phone camera.
                </p>
                {installPrompt ? (
                  <button
                    type="button"
                    onClick={handleInstallPwa}
                    className="w-full inline-flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold bg-[#C2410C] text-[#FAF8F3] hover:bg-[#9A3412] cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5" />
                    Install ReviewLens App Now
                  </button>
                ) : (
                  <p className="text-[10.5px] text-[var(--text-muted)]">
                    Tip: Use Chrome / Edge &rarr; <strong>Install App</strong> or Safari &rarr; <strong>Add to Home Screen</strong>.
                  </p>
                )}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Saved Insights Drawer Modal */}
      <AnimatePresence>
        {showSaved && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 bg-stone-950/60 backdrop-blur-xs flex items-center justify-center p-4"
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="card-editorial w-full max-w-md p-5 space-y-4 max-h-[80vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between border-b border-[var(--border)] pb-2.5">
                <div className="flex items-center gap-2 shrink-0">
                  <Bookmark className="w-4 h-4 text-[#C2410C]" />
                  <h2 className="text-sm font-bold">Saved Checks, Matchups &amp; Batches</h2>
                </div>
                <button
                  type="button"
                  onClick={() => setShowSaved(false)}
                  className="p-1 rounded border border-[var(--border)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              {savedItems.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)] py-4 text-center">
                  Nothing saved yet. Click <strong>Save Check</strong>, <strong>Save Matchup</strong>, or <strong>Save Batch</strong>.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {savedItems.map((item) => (
                    <div
                      key={item.id}
                      className="p-3 rounded-lg surface-well border border-[var(--border)] flex items-start justify-between gap-2 text-xs"
                    >
                      <button
                        type="button"
                        onClick={() => handleOpenSaved(item)}
                        className="text-left flex-1 space-y-0.5 cursor-pointer"
                      >
                        <div className="font-semibold text-[var(--text-primary)] hover:text-[#C2410C]">
                          {item.title}
                        </div>
                        <div className="text-[11px] text-[var(--text-secondary)] line-clamp-2">
                          {item.subtitle}
                        </div>
                        <div className="text-[10px] font-mono-tech text-[var(--text-muted)]">
                          {item.kind === "review"
                            ? "Review Check"
                            : item.kind === "batch"
                            ? "Batch Report"
                            : "Comparison"} &middot; {item.savedAt}
                        </div>
                      </button>
                      <button
                        type="button"
                        onClick={() => removeSavedInsight(item.id)}
                        aria-label="Delete saved item"
                        className="p-1 text-[var(--text-muted)] hover:text-red-600 cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

export default App;
