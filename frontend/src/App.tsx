import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  Bookmark,
  BookmarkCheck,
  CheckCircle2,
  Command,
  Copy,
  Download,
  FileSpreadsheet,
  Grid2x2,
  LogOut,
  MailCheck,
  Moon,
  Puzzle,
  QrCode,
  RotateCcw,
  Scale,
  Search,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Sun,
  Trash2,
  User,
  X,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import {
  confirmVerifyExistingEmail,
  fetchAuthCapabilities,
  fetchAuthMe,
  fetchOverview,
  fetchProducts,
  fetchWorkspace,
  logoutSession,
  saveWorkspace,
  startGuestSession,
  startVerifyExistingEmail,
} from "./api";
import type {
  AuthCapabilities,
  AuthUser,
  DealbreakerRules,
  OverviewResponse,
  ProductSummary,
  SavedInsightItem,
  ViewTab,
} from "./types";
import { AuthGateView } from "./components/AuthGateView";
import { NlpLabView } from "./components/NlpLabView";
import { CatalogView } from "./components/CatalogView";
import { CorpusView } from "./components/CorpusView";
import { CompareView } from "./components/CompareView";
import { BatchInsightsView } from "./components/BatchInsightsView";
import { DotGridBackdrop } from "./components/AnimatedPrimitives";

const TABS: { id: ViewTab; label: string; shortLabel: string; icon: typeof ShieldCheck }[] = [
  { id: "lab", label: "Review Check", shortLabel: "Check", icon: ShieldCheck },
  { id: "catalog", label: "Products", shortLabel: "Products", icon: Grid2x2 },
  { id: "compare", label: "Compare", shortLabel: "Compare", icon: Scale },
  { id: "batch", label: "Batch & CSV", shortLabel: "Batch", icon: FileSpreadsheet },
  { id: "corpus", label: "Review Search", shortLabel: "Search", icon: Search },
];

const USER_STORAGE_KEY = "reviewlens_v2_user";
const SAVED_STORAGE_KEY = "reviewlens_v2_saved";
const SHORTLIST_STORAGE_KEY = "reviewlens_v2_shortlist";
const DEALBREAKERS_STORAGE_KEY = "reviewlens_v2_dealbreakers";
const THEME_STORAGE_KEY = "reviewlens_v2_theme";
const TAB_STORAGE_KEY = "reviewlens_v2_tab";
const WELCOME_STORAGE_KEY = "reviewlens_v2_welcome_seen";

const DEFAULT_DEALBREAKERS: DealbreakerRules = {
  min_rating: 0,
  max_fake_pct: 40,
  min_overall_nss: -100,
  banned_keywords: [],
};

export function App() {
  const [user, setUser] = useState<AuthUser | null>(() => {
    try {
      const saved = localStorage.getItem(USER_STORAGE_KEY);
      return saved ? (JSON.parse(saved) as AuthUser) : null;
    } catch {
      return null;
    }
  });
  const [tab, setTab] = useState<ViewTab>(() => {
    try {
      const savedTab = sessionStorage.getItem(TAB_STORAGE_KEY) as ViewTab | null;
      if (savedTab && TABS.some((t) => t.id === savedTab)) return savedTab;
    } catch {
      // ignore
    }
    return "lab";
  });
  const [dark, setDark] = useState<boolean>(() => {
    try {
      return localStorage.getItem(THEME_STORAGE_KEY) === "dark";
    } catch {
      return false;
    }
  });
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [showQr, setShowQr] = useState(false);
  const [showExt, setShowExt] = useState(false);
  const [showSaved, setShowSaved] = useState(false);
  const [showPalette, setShowPalette] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState("");
  const [allCatalogProducts, setAllCatalogProducts] = useState<ProductSummary[]>([]);
  const [welcomeSeen, setWelcomeSeen] = useState<boolean>(() => {
    try {
      return localStorage.getItem(WELCOME_STORAGE_KEY) === "1";
    } catch {
      return false;
    }
  });
  const [handoffProduct, setHandoffProduct] = useState<{ productId: string; nonce: number } | null>(null);
  const [showAccount, setShowAccount] = useState(false);
  const [verifyOtpSent, setVerifyOtpSent] = useState(false);
  const [verifyCode, setVerifyCode] = useState("");
  const [verifyBusy, setVerifyBusy] = useState(false);
  const [verifyMsg, setVerifyMsg] = useState<{ kind: "ok" | "err"; text: string } | null>(null);
  const [shortlist, setShortlist] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem(SHORTLIST_STORAGE_KEY);
      return raw ? (JSON.parse(raw) as string[]) : [];
    } catch {
      return [];
    }
  });
  const [dealbreakers, setDealbreakers] = useState<DealbreakerRules>(() => {
    try {
      const raw = localStorage.getItem(DEALBREAKERS_STORAGE_KEY);
      return raw ? { ...DEFAULT_DEALBREAKERS, ...(JSON.parse(raw) as Partial<DealbreakerRules>) } : DEFAULT_DEALBREAKERS;
    } catch {
      return DEFAULT_DEALBREAKERS;
    }
  });
  const [syncReady, setSyncReady] = useState(false);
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
  const [toastState, setToastState] = useState<{ msg: string; undo?: () => void } | null>(null);
  const [caps, setCaps] = useState<AuthCapabilities | null>(null);
  const [installPrompt, setInstallPrompt] = useState<any>(null);

  const showToast = (msg: string, undo?: () => void) => {
    setToastState({ msg, undo });
    setTimeout(() => {
      setToastState((cur) => (cur?.msg === msg ? null : cur));
    }, undo ? 4200 : 2600);
  };

  const dismissWelcome = () => {
    setWelcomeSeen(true);
    try {
      localStorage.setItem(WELCOME_STORAGE_KEY, "1");
    } catch {
      // ignore
    }
  };

  const jumpToProduct = (productId: string) => {
    setShowSaved(false);
    setShowPalette(false);
    setTab("catalog");
    setHandoffProduct({ productId, nonce: Date.now() });
  };

  useEffect(() => {
    fetchOverview()
      .then(setOverview)
      .catch(() => setOverview(null));
    fetchAuthCapabilities()
      .then(setCaps)
      .catch(() => null);
    fetchAuthMe()
      .then((me) => {
        if (me.authenticated && me.user) {
          handleAuthenticated(me.user);
        } else {
          // Ensure guest cookie exists cleanly if localStorage holds an older guest session
          try {
            const raw = localStorage.getItem(USER_STORAGE_KEY);
            const cur = raw ? (JSON.parse(raw) as AuthUser) : null;
            if (cur?.auth_method === "guest") {
              startGuestSession().catch(() => null);
            }
          } catch {
            // ignore
          }
        }
      })
      .catch(() => null);
    fetchProducts({ sort_by: "reviews" })
      .then((res) => setAllCatalogProducts(res.items || []))
      .catch(() => null);

    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e);
    };
    window.addEventListener("beforeinstallprompt", onBeforeInstall);

    // Extension / Bookmarklet deep-link import (?check=... or ?batch=...)
    try {
      const sp = new URLSearchParams(window.location.search);
      const extCheck = sp.get("check");
      const extBatch = sp.get("batch");
      if (extCheck && extCheck.trim()) {
        setHandoffReview({ text: extCheck.trim(), rating: null, nonce: Date.now() });
        setTab("lab");
        if (!localStorage.getItem(USER_STORAGE_KEY)) {
          startGuestSession()
            .then((res) => {
              if (res.success && res.user) handleAuthenticated(res.user);
            })
            .catch(() => null);
        }
        sp.delete("check");
        window.history.replaceState({}, "", `${window.location.pathname}${sp.toString() ? `?${sp.toString()}` : ""}`);
      } else if (extBatch && extBatch.trim()) {
        const lines = extBatch
          .split(/\r?\n---\r?\n|\r?\n/)
          .map((s) => s.trim())
          .filter((s) => s.length >= 12)
          .slice(0, 40)
          .map((text) => ({ text, rating: null }));
        if (lines.length > 0) {
          setHandoffBatch({ label: "Browser Page Import", reviews: lines, nonce: Date.now() });
          setTab("batch");
          if (!localStorage.getItem(USER_STORAGE_KEY)) {
            startGuestSession()
              .then((res) => {
                if (res.success && res.user) handleAuthenticated(res.user);
              })
              .catch(() => null);
          }
        }
        sp.delete("batch");
        window.history.replaceState({}, "", `${window.location.pathname}${sp.toString() ? `?${sp.toString()}` : ""}`);
      }
    } catch {
      // ignore invalid URL search params
    }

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
    try {
      localStorage.setItem(THEME_STORAGE_KEY, dark ? "dark" : "light");
    } catch {
      // ignore
    }
  }, [dark]);

  useEffect(() => {
    try {
      sessionStorage.setItem(TAB_STORAGE_KEY, tab);
    } catch {
      // ignore
    }
  }, [tab]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setShowQr(false);
        setShowExt(false);
        setShowSaved(false);
        setShowPalette(false);
        setShowAccount(false);
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteQuery("");
        setShowPalette((prev) => !prev);
        return;
      }
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (e.key === "/" && tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") {
        e.preventDefault();
        setPaletteQuery("");
        setShowPalette(true);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  // Load workspace (saved checks, shortlist & dealbreakers) for authenticated accounts
  useEffect(() => {
    if (!user?.identifier || user.auth_method === "guest") {
      setSyncReady(false);
      return;
    }
    let active = true;
    fetchWorkspace(user.identifier)
      .then((ws) => {
        if (!active) return;
        if (ws.saved_items?.length) setSavedItems(ws.saved_items);
        if (ws.shortlist?.length) setShortlist(ws.shortlist);
        if (ws.dealbreakers && Object.keys(ws.dealbreakers).length > 0) {
          setDealbreakers({ ...DEFAULT_DEALBREAKERS, ...ws.dealbreakers });
        }
        setSyncReady(true);
      })
      .catch(() => {
        if (active) setSyncReady(true);
      });
    return () => {
      active = false;
    };
  }, [user?.identifier, user?.auth_method]);

  // Debounced server sync when authenticated workspace state updates
  useEffect(() => {
    try {
      localStorage.setItem(SHORTLIST_STORAGE_KEY, JSON.stringify(shortlist));
      localStorage.setItem(DEALBREAKERS_STORAGE_KEY, JSON.stringify(dealbreakers));
    } catch {
      // ignore storage errors
    }
    if (!syncReady || !user?.identifier || user.auth_method === "guest") return;
    const tid = setTimeout(() => {
      saveWorkspace({
        user_key: user.identifier,
        saved_items: savedItems,
        shortlist,
        dealbreakers,
      }).catch(() => null);
    }, 650);
    return () => clearTimeout(tid);
  }, [syncReady, user?.identifier, user?.auth_method, savedItems, shortlist, dealbreakers]);

  const toggleShortlist = (pid: string) => {
    setShortlist((prev) =>
      prev.includes(pid) ? prev.filter((x) => x !== pid) : [...prev, pid]
    );
  };

  const handleAuthenticated = (u: AuthUser) => {
    setUser(u);
    try {
      localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(u));
    } catch {
      // ignore storage errors
    }
  };

  const handleLogout = () => {
    setShowAccount(false);
    setVerifyOtpSent(false);
    setVerifyCode("");
    setVerifyMsg(null);
    setUser(null);
    logoutSession().catch(() => null);
    try {
      localStorage.removeItem(USER_STORAGE_KEY);
    } catch {
      // ignore
    }
  };

  const handleStartVerifyAccount = async () => {
    if (!user?.identifier) return;
    setVerifyBusy(true);
    setVerifyMsg(null);
    try {
      const res = await startVerifyExistingEmail(user.identifier);
      if (res.success && res.already_verified && res.user) {
        handleAuthenticated(res.user);
        setVerifyMsg({ kind: "ok", text: res.message });
      } else if (res.success) {
        setVerifyOtpSent(true);
        setVerifyCode("");
        setVerifyMsg({ kind: "ok", text: res.message });
      } else {
        setVerifyMsg({ kind: "err", text: res.message });
      }
    } catch (e: any) {
      setVerifyMsg({ kind: "err", text: e?.message || "Could not send verification code." });
    } finally {
      setVerifyBusy(false);
    }
  };

  const handleConfirmVerifyAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user?.identifier) return;
    setVerifyBusy(true);
    setVerifyMsg(null);
    try {
      const res = await confirmVerifyExistingEmail({ email: user.identifier, code: verifyCode });
      if (res.success && res.user) {
        handleAuthenticated(res.user);
        setVerifyOtpSent(false);
        setVerifyCode("");
        setVerifyMsg({ kind: "ok", text: res.message });
        showToast("Email verified — upgraded to Verified Member");
      } else {
        setVerifyMsg({ kind: "err", text: res.message });
      }
    } catch (err: any) {
      setVerifyMsg({ kind: "err", text: err?.message || "Verification failed." });
    } finally {
      setVerifyBusy(false);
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
    const removed = savedItems.find((x) => x.id === id);
    setSavedItems((prev) => {
      const next = prev.filter((x) => x.id !== id);
      try {
        localStorage.setItem(SAVED_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
    if (removed) {
      showToast(`Removed "${removed.title.slice(0, 32)}"`, () => {
        saveInsight(removed);
        setToastState(null);
      });
    }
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

  const mobileQrUrl =
    caps?.lan_urls?.[0] ||
    (typeof window !== "undefined" ? window.location.origin : "http://localhost:8000");

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.25 }}
      className="min-h-screen flex flex-col pb-20 lg:pb-10 relative"
    >
      <DotGridBackdrop />
      {/* Top Sticky Swiss Editorial Header */}
      <header className="sticky top-0 z-40 h-14 border-b surface-chrome backdrop-blur-sm">
        <div className="w-full max-w-7xl mx-auto h-full px-4 md:px-6 flex items-center justify-between gap-2.5">
          <div className="flex items-center gap-3 xl:gap-5 min-w-0 flex-1 overflow-hidden">
            <div className="flex items-center gap-2.5 shrink-0">
              <div className="w-7 h-7 rounded-md bg-[#C2410C] text-[#FAF8F3] font-mono-tech font-bold text-xs flex items-center justify-center">
                RL
              </div>
              <div className="leading-tight">
                <div className="font-serif-editorial text-lg tracking-tight leading-none">ReviewLens</div>
                <div className="text-[10px] font-mono-tech text-[var(--text-muted)] hidden xl:block">
                  Signal Intelligence
                </div>
              </div>
            </div>

            {/* Desktop Pill Navigation (React Bits PillNav style, switches cleanly to bottom dock below 1024px) */}
            <nav className="hidden lg:flex items-center gap-0.5 p-1 rounded-xl surface-well border border-[var(--border)] min-w-0 overflow-hidden">
              {TABS.map((t) => {
                const Icon = t.icon;
                const active = tab === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTab(t.id)}
                    className={`relative px-2 xl:px-2.5 py-1 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 whitespace-nowrap cursor-pointer transition-colors ${
                      active
                        ? "text-[#C2410C] dark:text-[#EA580C]"
                        : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    {active && (
                      <motion.div
                        layoutId="nav-pill"
                        transition={{ type: "spring", stiffness: 380, damping: 30 }}
                        className="absolute inset-0 rounded-lg bg-[var(--surface)] border border-[var(--border)] shadow-xs"
                      />
                    )}
                    <Icon className="w-3.5 h-3.5 shrink-0 relative z-10" />
                    <span className="xl:hidden relative z-10">{t.shortLabel}</span>
                    <span className="hidden xl:inline relative z-10">{t.label}</span>
                    {t.id === "compare" && compareIds.length > 0 && (
                      <span className="relative z-10 px-1.5 py-0.2 rounded-full bg-[#C2410C] text-[#FAF8F3] text-[10px] font-mono-tech">
                        {compareIds.length}
                      </span>
                    )}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-1.5 xl:gap-2 shrink-0">
            {installPrompt && (
              <button
                type="button"
                onClick={handleInstallPwa}
                title="Install ReviewLens App"
                className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-semibold bg-[#C2410C] text-[#FAF8F3] hover:bg-[#9A3412] cursor-pointer whitespace-nowrap"
              >
                <Download className="w-3.5 h-3.5 shrink-0" />
                <span>Install</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setPaletteQuery("");
                setShowPalette(true);
              }}
              aria-label="Quick Command Jump"
              title="Quick Jump & Search (Ctrl+K)"
              className="hidden md:inline-flex items-center gap-1.5 px-2 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] hover:border-[#C2410C] text-[11px] font-mono-tech text-[var(--text-muted)] cursor-pointer shrink-0"
            >
              <Command className="w-3.5 h-3.5" />
              <span className="hidden 2xl:inline">Ctrl+K</span>
            </button>
            <button
              type="button"
              onClick={() => setShowSaved(true)}
              aria-label="Saved Checks and Shortlist"
              title="Saved Checks & Buying Shortlist"
              className="relative p-2 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] cursor-pointer"
            >
              <Bookmark className="w-4 h-4" />
              {savedItems.length + shortlist.length > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#C2410C] text-[#FAF8F3] text-[9px] font-mono-tech font-bold flex items-center justify-center">
                  {savedItems.length + shortlist.length}
                </span>
              )}
            </button>
            <button
              type="button"
              onClick={() => setShowExt(true)}
              aria-label="Chrome and Edge Extension"
              title="Browser Extension & Bookmarklet"
              className="hidden sm:inline-flex p-2 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] cursor-pointer"
            >
              <Puzzle className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => setShowQr(true)}
              aria-label="Open on Phone QR"
              title="Open on Mobile Phone (QR)"
              className="hidden sm:inline-flex p-2 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] cursor-pointer"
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
              onClick={() => {
                setVerifyMsg(null);
                setShowAccount(true);
              }}
              aria-label="Account Profile"
              title={`${user.display_name} (${user.tier}) — Account & Session`}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] hover:border-[#C2410C] text-xs font-medium cursor-pointer"
            >
              <User className="w-3.5 h-3.5 text-[#C2410C]" />
              <span className="max-w-24 truncate hidden sm:inline">{user.display_name}</span>
            </button>
          </div>
        </div>
      </header>

      {/* Main Content with Instant Reliable View Transition */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 md:px-6 py-5 md:py-7 space-y-4">
        {!welcomeSeen && (
          <div className="card-editorial px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2.5 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--text-primary)]">
                <Sparkles className="w-3.5 h-3.5 text-[#C2410C]" />
                What are you checking today?
              </span>
              <button
                type="button"
                onClick={() => {
                  setTab("lab");
                  dismissWelcome();
                }}
                className="px-2.5 py-1 rounded-md border border-[var(--border)] surface-well hover:border-[#C2410C] font-medium cursor-pointer"
              >
                Check a Review
              </button>
              <button
                type="button"
                onClick={() => {
                  setTab("catalog");
                  dismissWelcome();
                }}
                className="px-2.5 py-1 rounded-md border border-[var(--border)] surface-well hover:border-[#C2410C] font-medium cursor-pointer"
              >
                Browse Top Brands
              </button>
              <button
                type="button"
                onClick={() => {
                  setTab("compare");
                  dismissWelcome();
                }}
                className="px-2.5 py-1 rounded-md border border-[var(--border)] surface-well hover:border-[#C2410C] font-medium cursor-pointer"
              >
                Compare Products
              </button>
            </div>
            <button
              type="button"
              onClick={dismissWelcome}
              aria-label="Dismiss welcome guide"
              className="p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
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
              shortlist={shortlist}
              onToggleShortlist={toggleShortlist}
              dealbreakers={dealbreakers}
              onUpdateDealbreakers={setDealbreakers}
              handoffProduct={handoffProduct}
              spotlight={overview?.corpus?.spotlight}
              onToast={showToast}
            />
          )}
          {tab === "compare" && (
            <CompareView
              compareIds={compareIds}
              onSetCompareIds={setCompareIds}
              onSaveInsight={saveInsight}
              shortlist={shortlist}
              onToggleShortlist={toggleShortlist}
              dealbreakers={dealbreakers}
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
        {toastState && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            className="fixed bottom-16 md:bottom-6 right-4 z-[70] px-3.5 py-2 rounded-lg bg-[#171614] text-[#FAF8F3] border border-[#C2410C] text-xs font-medium shadow-md flex items-center gap-3"
          >
            <span>{toastState.msg}</span>
            {toastState.undo && (
              <button
                type="button"
                onClick={toastState.undo}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#C2410C] text-[#FAF8F3] text-[11px] font-semibold hover:bg-[#9A3412] cursor-pointer"
              >
                <RotateCcw className="w-3 h-3" />
                Undo
              </button>
            )}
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
                <motion.div
                  animate={{ scale: active ? 1.12 : 1, y: active ? -1 : 0 }}
                  transition={{ type: "spring", stiffness: 380, damping: 24 }}
                >
                  <Icon className="w-4 h-4" />
                </motion.div>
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

      {/* Unified Saved Checks & Pinned Shortlist Drawer */}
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
              className="card-editorial w-full max-w-md p-5 space-y-4 max-h-[82vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between border-b border-[var(--border)] pb-2.5">
                <div className="flex items-center gap-2 shrink-0">
                  <Bookmark className="w-4 h-4 text-[#C2410C]" />
                  <h2 className="text-sm font-bold">Saved Checks &amp; Buying Shortlist</h2>
                </div>
                <button
                  type="button"
                  onClick={() => setShowSaved(false)}
                  className="p-1 rounded border border-[var(--border)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Pinned Shortlist Products */}
              <div className="space-y-2">
                <div className="text-[11px] font-mono-tech uppercase tracking-wider text-[var(--text-muted)] flex items-center justify-between">
                  <span>Pinned Shortlist ({shortlist.length})</span>
                  {shortlist.length > 0 && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowSaved(false);
                        setTab("catalog");
                      }}
                      className="text-[#C2410C] hover:underline cursor-pointer"
                    >
                      Open in Products
                    </button>
                  )}
                </div>
                {shortlist.length === 0 ? (
                  <p className="text-[11.5px] text-[var(--text-muted)] p-2.5 rounded surface-well border border-[var(--border)]">
                    No pinned products yet. Tap the bookmark button on any product card to track it here.
                  </p>
                ) : (
                  <div className="space-y-1.5">
                    {shortlist.map((pid) => {
                      const prod = allCatalogProducts.find((p) => p.product_id === pid);
                      return (
                        <div
                          key={pid}
                          className="p-2.5 rounded-lg surface-well border border-[var(--border)] flex items-center justify-between gap-2 text-xs"
                        >
                          <button
                            type="button"
                            onClick={() => jumpToProduct(pid)}
                            className="text-left flex-1 min-w-0 cursor-pointer"
                          >
                            <div className="font-semibold text-[var(--text-primary)] hover:text-[#C2410C] truncate">
                              {prod ? `${prod.brand ? `${prod.brand} — ` : ""}${prod.title}` : pid}
                            </div>
                            {prod && (
                              <div className="text-[10.5px] font-mono-tech text-[var(--text-muted)]">
                                {prod.avg_rating.toFixed(2)}&#9733; &middot; {prod.review_count.toLocaleString()} reviews
                              </div>
                            )}
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              toggleShortlist(pid);
                              showToast("Removed from Buying Shortlist", () => {
                                toggleShortlist(pid);
                                setToastState(null);
                              });
                            }}
                            aria-label="Unpin from shortlist"
                            className="p-1 text-[var(--text-muted)] hover:text-red-600 cursor-pointer"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Saved Checks / Matchups / Batches */}
              <div className="space-y-2 pt-2 border-t border-[var(--border)]">
                <div className="text-[11px] font-mono-tech uppercase tracking-wider text-[var(--text-muted)]">
                  Saved Checks, Matchups &amp; Batches ({savedItems.length})
                </div>
                {savedItems.length === 0 ? (
                  <p className="text-xs text-[var(--text-muted)] py-3 text-center">
                    Nothing saved yet. Click <strong>Save Check</strong>, <strong>Save Matchup</strong>, or <strong>Save Batch</strong>.
                  </p>
                ) : (
                  <div className="space-y-2">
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
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Browser Extension & Bookmarklet Modal */}
      <AnimatePresence>
        {showExt && (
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
              className="card-editorial w-full max-w-md p-5 space-y-4"
            >
              <div className="flex items-center justify-between border-b border-[var(--border)] pb-2.5">
                <div className="flex items-center gap-2">
                  <Puzzle className="w-4 h-4 text-[#C2410C]" />
                  <h2 className="text-sm font-bold">Chrome &amp; Edge Extension</h2>
                </div>
                <button
                  type="button"
                  onClick={() => setShowExt(false)}
                  className="p-1 rounded border border-[var(--border)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="space-y-2.5 text-xs text-[var(--text-secondary)]">
                <p>
                  Highlight any customer review on Amazon, Flipkart, Best Buy, or any store and send it directly into ReviewLens — or send all visible page reviews to Batch analysis.
                </p>
                <a
                  href="/api/v2/extension.zip"
                  download="reviewlens-extension.zip"
                  className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] inline-flex items-center justify-center gap-2"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download Extension (.zip)
                </a>
                <ol className="list-decimal list-inside space-y-1 text-[11px] p-3 rounded-lg surface-well border border-[var(--border)]">
                  <li>Unzip <strong>reviewlens-extension.zip</strong> anywhere on your laptop.</li>
                  <li>Open <strong>chrome://extensions</strong> or <strong>edge://extensions</strong> and toggle <strong>Developer mode</strong> on.</li>
                  <li>Click <strong>Load unpacked</strong> and select the unzipped folder.</li>
                </ol>
              </div>

              <div className="pt-2 border-t border-[var(--border)] space-y-2">
                <div className="text-[11px] font-mono-tech uppercase text-[var(--text-muted)]">
                  Instant Zero-Install Bookmarklet
                </div>
                <p className="text-[11px] text-[var(--text-secondary)]">
                  Drag this button to your Bookmarks Bar, or copy it as a bookmark URL:
                </p>
                <div className="flex items-center gap-2">
                  <a
                    href={`javascript:(function(){var s=(window.getSelection&&window.getSelection().toString().trim())||"";if(!s){alert("Highlight a customer review first, then click Check on ReviewLens.");return;}window.open("${window.location.origin}/?check="+encodeURIComponent(s.slice(0,4000)),"_blank");})();`}
                    onClick={(e) => {
                      e.preventDefault();
                      showToast("Drag this pill onto your browser Bookmarks Bar!");
                    }}
                    className="flex-1 py-2 px-3 rounded-lg text-xs font-semibold bg-[#171614] text-[#FAF8F3] text-center border border-[#C2410C] cursor-grab"
                  >
                    Check on ReviewLens
                  </a>
                  <button
                    type="button"
                    onClick={() => {
                      const code = `javascript:(function(){var s=(window.getSelection&&window.getSelection().toString().trim())||"";if(!s){alert("Highlight a customer review first, then click Check on ReviewLens.");return;}window.open("${window.location.origin}/?check="+encodeURIComponent(s.slice(0,4000)),"_blank");})();`;
                      navigator.clipboard?.writeText(code);
                      showToast("Bookmarklet code copied");
                    }}
                    className="px-3 py-2 rounded-lg text-xs font-medium border border-[var(--border)] surface-well hover:border-[#C2410C] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Copy className="w-3.5 h-3.5" />
                    Copy
                  </button>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Account Profile & Session Modal */}
      <AnimatePresence>
        {showAccount && (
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
              className="card-editorial w-full max-w-sm p-5 space-y-4"
            >
              <div className="flex items-center justify-between border-b border-[var(--border)] pb-2.5">
                <div className="flex items-center gap-2 shrink-0">
                  <User className="w-4 h-4 text-[#C2410C]" />
                  <h2 className="text-sm font-bold">Account &amp; Session</h2>
                </div>
                <button
                  type="button"
                  onClick={() => setShowAccount(false)}
                  className="p-1 rounded border border-[var(--border)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="p-3.5 rounded-lg surface-well border border-[var(--border)] space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-sm text-[var(--text-primary)] truncate">
                    {user.display_name}
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-mono-tech font-semibold border ${
                      user.email_verified
                        ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800"
                        : "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800"
                    }`}
                  >
                    {user.email_verified ? (
                      <>
                        <CheckCircle2 className="w-3 h-3" />
                        Email Verified
                      </>
                    ) : (
                      <>
                        <ShieldAlert className="w-3 h-3" />
                        {user.tier}
                      </>
                    )}
                  </span>
                </div>
                <div className="text-[11px] font-mono-tech text-[var(--text-muted)] break-all">
                  {user.identifier}
                </div>
                <div className="flex items-center justify-between text-[11px] text-[var(--text-secondary)] pt-1 border-t border-[var(--border)]">
                  <span>Saved Checks &amp; Shortlist</span>
                  <span className="font-mono-tech font-semibold">
                    {savedItems.length} saved &middot; {shortlist.length} pinned
                  </span>
                </div>
                {user.auth_method !== "guest" && (
                  <div className="flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
                    <span>Cloud / Server Sync</span>
                    <span className="font-mono-tech font-semibold text-emerald-600">
                      {syncReady ? "Active (Synced)" : "Connected"}
                    </span>
                  </div>
                )}
                {user.member_since && (
                  <div className="flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
                    <span>Member Since</span>
                    <span className="font-mono-tech font-semibold">{user.member_since}</span>
                  </div>
                )}
              </div>

              {verifyMsg && (
                <div
                  className={`p-2.5 rounded-md text-xs border ${
                    verifyMsg.kind === "ok"
                      ? "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900"
                      : "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-900"
                  }`}
                >
                  {verifyMsg.text}
                </div>
              )}

              {!user.email_verified && user.auth_method === "email_password" && (
                <div className="space-y-2.5">
                  {!verifyOtpSent ? (
                    <button
                      type="button"
                      disabled={verifyBusy}
                      onClick={handleStartVerifyAccount}
                      className="w-full py-2 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                    >
                      <MailCheck className="w-3.5 h-3.5" />
                      {verifyBusy ? "Sending OTP..." : "Verify Your Email (6-Digit OTP)"}
                    </button>
                  ) : (
                    <form onSubmit={handleConfirmVerifyAccount} className="space-y-2">
                      <input
                        type="text"
                        inputMode="numeric"
                        maxLength={6}
                        value={verifyCode}
                        onChange={(e) => setVerifyCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                        placeholder="Enter 6-digit OTP code"
                        className="w-full px-3 py-2 text-center font-mono-tech text-sm font-bold tracking-widest rounded-md input-editorial"
                      />
                      <button
                        type="submit"
                        disabled={verifyBusy || verifyCode.length < 6}
                        className="w-full py-2 rounded-lg text-xs font-semibold bg-[#171614] hover:bg-[#C2410C] text-[#FAF8F3] cursor-pointer disabled:opacity-50"
                      >
                        {verifyBusy ? "Verifying..." : "Confirm & Upgrade Account"}
                      </button>
                    </form>
                  )}
                </div>
              )}

              {user.auth_method === "guest" && (
                <p className="text-[11px] text-[var(--text-muted)] leading-relaxed">
                  Guest sessions keep your saved checks locally on this device. Sign out below to create a verified email account anytime.
                </p>
              )}

              <div className="grid grid-cols-2 gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setShowAccount(false);
                    setShowQr(true);
                  }}
                  className="py-2 px-2.5 rounded-lg text-[11px] font-medium border border-[var(--border)] surface-well hover:border-[#C2410C] inline-flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <QrCode className="w-3.5 h-3.5 text-[#C2410C]" />
                  Phone QR
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowAccount(false);
                    setShowExt(true);
                  }}
                  className="py-2 px-2.5 rounded-lg text-[11px] font-medium border border-[var(--border)] surface-well hover:border-[#C2410C] inline-flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <Puzzle className="w-3.5 h-3.5 text-[#C2410C]" />
                  Extension
                </button>
              </div>

              <button
                type="button"
                onClick={handleLogout}
                className="w-full py-2 rounded-lg text-xs font-semibold border border-[var(--border)] bg-[var(--surface-subtle)] hover:border-red-500 hover:text-red-600 inline-flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5" />
                {user.auth_method === "guest" ? "Switch to Verified Account / Sign In" : "Sign Out"}
              </button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Desktop Ctrl+K Quick Command Palette */}
      <AnimatePresence>
        {showPalette && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setShowPalette(false)}
            className="fixed inset-0 z-50 bg-stone-950/60 backdrop-blur-xs flex items-start justify-center p-4 pt-16 md:pt-24"
          >
            <motion.div
              initial={{ scale: 0.96, opacity: 0, y: -8 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.96, opacity: 0, y: -8 }}
              onClick={(e) => e.stopPropagation()}
              className="card-editorial w-full max-w-lg overflow-hidden shadow-xl"
            >
              <div className="flex items-center gap-2.5 px-3.5 py-2.5 border-b border-[var(--border)]">
                <Search className="w-4 h-4 text-[#C2410C] shrink-0" />
                <input
                  type="text"
                  autoFocus
                  value={paletteQuery}
                  onChange={(e) => setPaletteQuery(e.target.value)}
                  placeholder="Jump to brand, product, or workspace tab..."
                  className="flex-1 bg-transparent text-xs md:text-sm focus:outline-none text-[var(--text-primary)]"
                />
                <span className="text-[10px] font-mono-tech text-[var(--text-muted)] px-1.5 py-0.5 rounded border border-[var(--border)]">
                  ESC
                </span>
              </div>
              <div className="max-h-72 overflow-y-auto p-2 space-y-1 text-xs">
                {!paletteQuery.trim() && (
                  <div className="px-2 py-1 text-[10px] font-mono-tech uppercase text-[var(--text-muted)]">
                    Quick Navigation
                  </div>
                )}
                {TABS.filter((t) =>
                  !paletteQuery.trim() ||
                  t.label.toLowerCase().includes(paletteQuery.toLowerCase())
                ).map((t) => {
                  const Icon = t.icon;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => {
                        setTab(t.id);
                        setShowPalette(false);
                      }}
                      className="w-full px-2.5 py-2 rounded-md flex items-center justify-between hover:bg-[var(--surface-subtle)] cursor-pointer text-left"
                    >
                      <span className="inline-flex items-center gap-2 font-medium">
                        <Icon className="w-3.5 h-3.5 text-[#C2410C]" />
                        {t.label}
                      </span>
                      <ArrowRight className="w-3.5 h-3.5 text-[var(--text-muted)]" />
                    </button>
                  );
                })}
                {allCatalogProducts
                  .filter((p) => {
                    const q = paletteQuery.trim().toLowerCase();
                    if (!q) return shortlist.includes(p.product_id);
                    return (
                      p.title.toLowerCase().includes(q) ||
                      (p.brand || "").toLowerCase().includes(q) ||
                      p.category.toLowerCase().includes(q)
                    );
                  })
                  .slice(0, 7)
                  .map((p) => (
                    <button
                      key={p.product_id}
                      type="button"
                      onClick={() => jumpToProduct(p.product_id)}
                      className="w-full px-2.5 py-2 rounded-md flex items-center justify-between gap-2 hover:bg-[var(--surface-subtle)] cursor-pointer text-left"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold truncate text-[var(--text-primary)]">
                          {p.brand ? `${p.brand} — ` : ""}
                          {p.title}
                        </div>
                        <div className="text-[10.5px] font-mono-tech text-[var(--text-muted)]">
                          {p.category} &middot; {p.avg_rating.toFixed(2)}&#9733;
                        </div>
                      </div>
                      <BookmarkCheck
                        className={`w-3.5 h-3.5 shrink-0 ${
                          shortlist.includes(p.product_id) ? "text-[#C2410C]" : "text-[var(--text-muted)]"
                        }`}
                      />
                    </button>
                  ))}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

export default App;
