import React, { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Eye,
  EyeOff,
  GitBranch,
  Lock,
  Mail,
  Moon,
  RotateCcw,
  ShieldCheck,
  Sun,
  UserCheck,
} from "lucide-react";
import {
  completePasswordReset,
  fetchAuthCapabilities,
  loginWithEmail,
  registerWithEmailOtp,
  requestPasswordReset,
  startGuestSession,
  verifySignupOtp,
} from "../api";
import type { AuthCapabilities, AuthUser, OverviewResponse } from "../types";
import { IntroCurtain } from "./IntroCurtain";

interface Props {
  dark: boolean;
  onToggleDark: () => void;
  overview: OverviewResponse | null;
  onAuthenticated: (user: AuthUser) => void;
}

const SANDBOX_TOKENS = [
  { id: 0, text: "OLED display", role: "target", base: 0.0 },
  { id: 1, text: "is", role: "neutral", base: 0.0 },
  { id: 2, text: "crisp", role: "pos", base: 0.48 },
  { id: 3, text: ", but", role: "pivot", base: 0.0 },
  { id: 4, text: "autofocus", role: "target", base: 0.0 },
  { id: 5, text: "is", role: "neutral", base: 0.0 },
  { id: 6, text: "not", role: "negator", base: -0.35 },
  { id: 7, text: "reliable", role: "neg", base: -0.36 },
];

const LENSES = [
  { id: "clauses", label: "Clauses", icon: Cpu },
  { id: "syntax", label: "Syntax Links", icon: GitBranch },
  { id: "models", label: "3 Models", icon: ShieldCheck },
] as const;

const ARCH_STEPS = [
  {
    num: 1,
    title: "Inspect Mixed Sentiment",
    desc: "Contrastive conjunction splitting keeps display praise separate from camera or support defects.",
  },
  {
    num: 2,
    title: "Perturb & Parse Syntax",
    desc: "Toggle any word live to measure Transformer attribution and trace grammatical negation arcs.",
  },
  {
    num: 3,
    title: "Audit Authenticity & Compare",
    desc: "Cross-check 9 stylometric signals against verified corpora and enforce evidence-gated comparisons.",
  },
];

export const AuthGateView: React.FC<Props> = ({
  dark,
  onToggleDark,
  overview,
  onAuthenticated,
}) => {
  const [showIntro, setShowIntro] = useState(true);
  const [mode, setMode] = useState<"signin" | "signup" | "otp" | "forgot" | "reset">("signin");
  const [caps, setCaps] = useState<AuthCapabilities | null>(null);

  // Interactive mini-sandbox on Login Bento
  const [activeLens, setActiveLens] = useState<"clauses" | "syntax" | "models">("clauses");
  const [mutedIds, setMutedIds] = useState<number[]>([]);

  // Auth inputs
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPw, setConfirmPw] = useState("");
  const [showPw, setShowPw] = useState(false);

  const [otpDigits, setOtpDigits] = useState<string[]>(["", "", "", "", "", ""]);
  const otpRefs = useRef<(HTMLInputElement | null)[]>([]);
  const [maskedEmail, setMaskedEmail] = useState("");
  const [cooldown, setCooldown] = useState(0);

  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "err" | "ok"; text: string } | null>(null);

  useEffect(() => {
    fetchAuthCapabilities()
      .then(setCaps)
      .catch(() => null);
  }, []);

  useEffect(() => {
    if (cooldown <= 0) return;
    const id = setTimeout(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearTimeout(id);
  }, [cooldown]);

  const toggleSandboxToken = (id: number) => {
    setMutedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  // Compute responsive live preview score for interactive mini-sandbox
  const notMuted = !mutedIds.includes(6);
  const crispActive = !mutedIds.includes(2);
  const reliableActive = !mutedIds.includes(7);
  const clause1Pct = crispActive ? 92 : 50;
  const clause2Pct = !reliableActive ? 48 : notMuted ? 14 : 88;
  const overallLabel =
    !reliableActive && crispActive
      ? "POSITIVE"
      : !notMuted && reliableActive
      ? "POSITIVE"
      : crispActive && notMuted
      ? "MIXED / NEG"
      : "NEUTRAL";

  const pwStrength = (() => {
    let score = 0;
    if (password.length >= 8) score++;
    if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score++;
    if (/\d/.test(password) || /[^A-Za-z0-9]/.test(password)) score++;
    return score;
  })();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const res = await loginWithEmail({ email, password });
      if (res.success && res.user) {
        onAuthenticated(res.user);
      } else {
        setNotice({ kind: "err", text: res.message });
      }
    } catch (err: any) {
      setNotice({ kind: "err", text: err?.message || "Unable to sign in." });
    } finally {
      setBusy(false);
    }
  };

  const handleSignup = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const res = await registerWithEmailOtp({
        name,
        email,
        password,
        confirm_password: confirmPw,
      });
      if (res.success && res.requires_verification) {
        setMaskedEmail(res.masked_email || email);
        setCooldown(res.cooldown_seconds || 60);
        setOtpDigits(["", "", "", "", "", ""]);
        setMode("otp");
        setNotice({ kind: "ok", text: res.message });
      } else {
        setNotice({ kind: "err", text: res.message });
      }
    } catch (err: any) {
      setNotice({ kind: "err", text: err?.message || "Unable to start sign-up." });
    } finally {
      setBusy(false);
    }
  };

  const handleForgotSend = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const res = await requestPasswordReset(email);
      if (res.success) {
        setMaskedEmail(res.masked_email || email);
        setCooldown(res.cooldown_seconds || 60);
        setOtpDigits(["", "", "", "", "", ""]);
        setPassword("");
        setConfirmPw("");
        setMode("reset");
        setNotice({ kind: "ok", text: res.message });
      } else {
        setNotice({ kind: "err", text: res.message });
      }
    } catch (err: any) {
      setNotice({ kind: "err", text: err?.message || "Unable to send reset code." });
    } finally {
      setBusy(false);
    }
  };

  const handleResetComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const res = await completePasswordReset({
        email,
        code: otpDigits.join(""),
        new_password: password,
        confirm_password: confirmPw,
      });
      if (res.success) {
        setMode("signin");
        setPassword("");
        setConfirmPw("");
        setNotice({ kind: "ok", text: res.message });
      } else {
        setNotice({ kind: "err", text: res.message });
      }
    } catch (err: any) {
      setNotice({ kind: "err", text: err?.message || "Password reset failed." });
    } finally {
      setBusy(false);
    }
  };

  const handleOtpInput = (idx: number, val: string) => {
    const clean = val.replace(/\D/g, "");
    if (!clean) {
      const next = [...otpDigits];
      next[idx] = "";
      setOtpDigits(next);
      return;
    }
    if (clean.length > 1) {
      const next = [...otpDigits];
      for (let i = 0; i < 6 && i < clean.length; i++) {
        next[i] = clean[i];
      }
      setOtpDigits(next);
      otpRefs.current[Math.min(clean.length, 5)]?.focus();
      return;
    }
    const next = [...otpDigits];
    next[idx] = clean;
    setOtpDigits(next);
    if (idx < 5) otpRefs.current[idx + 1]?.focus();
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const res = await verifySignupOtp({ email, code: otpDigits.join("") });
      if (res.success && res.user) {
        onAuthenticated(res.user);
      } else {
        setNotice({ kind: "err", text: res.message });
      }
    } catch (err: any) {
      setNotice({ kind: "err", text: err?.message || "Verification failed." });
    } finally {
      setBusy(false);
    }
  };

  const handleGuest = async () => {
    setBusy(true);
    try {
      const res = await startGuestSession();
      onAuthenticated(res.user);
    } finally {
      setBusy(false);
    }
  };

  const totalReviews = overview?.corpus?.total_reviews || 115418;
  const cdRingRadius = 9;
  const cdRingCirc = 2 * Math.PI * cdRingRadius;

  return (
    <div className="min-h-screen flex flex-col">
      <AnimatePresence>
        {showIntro && <IntroCurtain onDone={() => setShowIntro(false)} />}
      </AnimatePresence>

      {/* Clean Standalone Product Header */}
      <header className="h-14 border-b surface-chrome px-4 md:px-8 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-md bg-[#C2410C] text-[#FAF8F3] font-mono-tech font-bold text-xs flex items-center justify-center">
            RL
          </div>
          <span className="font-serif-editorial text-lg tracking-tight">ReviewLens</span>
          <span className="hidden sm:inline-block text-[10px] font-mono-tech uppercase px-1.5 py-0.5 rounded border border-[var(--border)] text-[var(--text-muted)]">
            Signal Intelligence
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowIntro(true)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] text-[11px] font-mono-tech btn-tactile cursor-pointer"
          >
            <RotateCcw className="w-3 h-3 text-[#C2410C]" />
            <span className="hidden sm:inline">Replay intro</span>
          </button>
          <button
            type="button"
            onClick={onToggleDark}
            aria-label="Toggle theme"
            className="p-2 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] btn-tactile cursor-pointer"
          >
            {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </header>

      {/* Main Split Portal */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 md:px-8 py-7 md:py-10 space-y-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-7 items-center">
          {/* Left on Desktop / Second on Mobile: Interactive Copper & Carbon Bento Showcase */}
          <motion.div
            initial={{ opacity: 0, x: -12 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.35 }}
            className="order-2 lg:order-1 lg:col-span-7 space-y-5"
          >
            <div className="space-y-2.5">
              <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--surface)] text-[11px] font-mono-tech text-[var(--text-secondary)]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#C2410C]" />
                MULTI-MODEL NLP &middot; {totalReviews.toLocaleString()} REAL REVIEWS
              </div>
              <h1 className="font-serif-editorial text-3xl sm:text-[2.75rem] tracking-tight leading-[1.08]">
                Understand every product review before you decide.
              </h1>
              <p className="text-sm sm:text-base text-[var(--text-secondary)] max-w-xl leading-relaxed">
                Decompose conflicting opinions clause by clause, test Transformer sensitivity one word at a time, and flag synthetic campaigns with empirical precision.
              </p>
            </div>

            {/* Bento Grid: 2 Sandstone KPI Tiles + Interactive Deep Carbon Sandbox */}
            <div className="grid grid-cols-2 gap-3">
              <div className="card-editorial p-4 flex flex-col justify-between">
                <div className="flex items-center justify-between text-[10px] font-mono-tech text-[var(--text-muted)]">
                  <span>01 / FTS5 CORPUS</span>
                  <span className="w-1.5 h-1.5 rounded-full bg-[#C2410C]" />
                </div>
                <div className="font-serif-editorial text-3xl sm:text-[2rem] tracking-tight mt-1.5">
                  {totalReviews.toLocaleString()}
                </div>
                <div className="text-[11px] text-[var(--text-muted)] mt-0.5">
                  Amazon Electronics &amp; Deceptive Corpus
                </div>
              </div>

              <div className="card-editorial p-4 flex flex-col justify-between">
                <div className="flex items-center justify-between text-[10px] font-mono-tech text-[var(--text-muted)]">
                  <span>02 / FAKE REVIEW F1</span>
                  <span className="text-[#B45309] dark:text-[#F59E0B] font-semibold">VERIFIED</span>
                </div>
                <div className="font-serif-editorial text-3xl sm:text-[2rem] tracking-tight mt-1.5">
                  94.8%
                </div>
                <div className="text-[11px] text-[var(--text-muted)] mt-0.5">
                  Deep Context AI + Stylometry Shield
                </div>
              </div>

              {/* Interactive Carbon & Copper Showcase Card */}
              <div className="col-span-2 card-carbon p-5 sm:p-6 space-y-4 overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-mono-tech font-semibold text-[#F59E0B] tracking-wider">
                    03 / INTERACTIVE LIVE SANDBOX — CLICK ANY WORD
                  </span>
                  <div className="flex gap-1 bg-white/5 p-0.5 rounded-md border border-white/10">
                    {LENSES.map((l) => {
                      const Icon = l.icon;
                      const active = activeLens === l.id;
                      return (
                        <button
                          key={l.id}
                          type="button"
                          onClick={() => setActiveLens(l.id)}
                          className={`px-2 py-1 rounded text-[10.5px] font-mono-tech inline-flex items-center gap-1 cursor-pointer transition-colors ${
                            active
                              ? "bg-[#C2410C] text-[#FAF8F3]"
                              : "text-[#D6D0C4] hover:text-white"
                          }`}
                        >
                          <Icon className="w-3 h-3" />
                          <span>{l.label}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Clickable Tokens Inside Carbon Card */}
                <div className="flex flex-wrap items-center gap-1.5 bg-white/5 border border-white/10 rounded-lg p-3">
                  {SANDBOX_TOKENS.map((t) => {
                    const muted = mutedIds.includes(t.id);
                    const interactive = t.id !== 3;
                    return (
                      <button
                        key={t.id}
                        type="button"
                        disabled={!interactive}
                        onClick={() => interactive && toggleSandboxToken(t.id)}
                        className={`px-2 py-1 rounded text-xs font-mono-tech border transition-all ${
                          !interactive
                            ? "border-transparent text-[#F59E0B] font-semibold cursor-default"
                            : muted
                            ? "line-through opacity-40 border-dashed border-white/30 bg-transparent text-[#D6D0C4] cursor-pointer"
                            : t.role === "pos"
                            ? "bg-amber-500/20 border-amber-400/50 text-amber-200 cursor-pointer hover:bg-amber-500/30"
                            : t.role === "negator" || t.role === "neg"
                            ? "bg-red-500/20 border-red-400/50 text-red-200 cursor-pointer hover:bg-red-500/30"
                            : "bg-white/10 border-white/15 text-[#F4F0E8] cursor-pointer hover:border-[#F59E0B]"
                        }`}
                      >
                        {t.text}
                      </button>
                    );
                  })}
                  {mutedIds.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setMutedIds([])}
                      className="ml-auto text-[10.5px] font-mono-tech text-[#F59E0B] underline cursor-pointer"
                    >
                      reset
                    </button>
                  )}
                </div>

                <AnimatePresence mode="wait">
                  {activeLens === "clauses" && (
                    <motion.div
                      key="lens-clauses"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.18 }}
                      className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs"
                    >
                      <div className="p-2.5 rounded-lg bg-white/5 border border-white/10 space-y-1.5">
                        <div className="flex justify-between font-mono-tech text-[10.5px] text-[#D6D0C4]">
                          <span>Display &amp; Visuals</span>
                          <span className="text-amber-300 font-semibold">{clause1Pct}% pos</span>
                        </div>
                        <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
                          <motion.div
                            className="h-full bg-[#D97706]"
                            animate={{ width: `${clause1Pct}%` }}
                            transition={{ type: "spring", stiffness: 260, damping: 24 }}
                          />
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-white/5 border border-white/10 space-y-1.5">
                        <div className="flex justify-between font-mono-tech text-[10.5px] text-[#D6D0C4]">
                          <span>Camera &amp; Optics</span>
                          <span className="text-[#F59E0B] font-semibold">
                            {clause2Pct}% pos ({overallLabel})
                          </span>
                        </div>
                        <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
                          <motion.div
                            className="h-full bg-[#C2410C]"
                            animate={{ width: `${clause2Pct}%` }}
                            transition={{ type: "spring", stiffness: 260, damping: 24 }}
                          />
                        </div>
                      </div>
                    </motion.div>
                  )}

                  {activeLens === "syntax" && (
                    <motion.div
                      key="lens-syntax"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.18 }}
                      className="flex flex-wrap gap-2 text-[11px] font-mono-tech"
                    >
                      <span className="px-2.5 py-1.5 rounded bg-white/10 border border-white/15">
                        OLED display &rarr; crisp <span className="text-amber-300">[nsubj&rarr;acomp]</span>
                      </span>
                      <span className="px-2.5 py-1.5 rounded bg-red-500/15 border border-red-400/35 text-red-200">
                        {notMuted ? "not -> reliable [neg flip]" : "reliable [negation muted]"}
                      </span>
                    </motion.div>
                  )}

                  {activeLens === "models" && (
                    <motion.div
                      key="lens-models"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.18 }}
                      className="grid grid-cols-3 gap-2 text-[11px] font-mono-tech text-center"
                    >
                      <div className="p-2 rounded bg-white/5 border border-white/10">
                        <div className="text-[#9C9587] text-[9.5px]">Deep Context AI</div>
                        <div className="font-bold text-[#F59E0B] mt-0.5">{overallLabel}</div>
                      </div>
                      <div className="p-2 rounded bg-white/5 border border-white/10">
                        <div className="text-[#9C9587] text-[9.5px]">Phrase Signal</div>
                        <div className="font-bold text-[#F4F0E8] mt-0.5">
                          {notMuted ? "NEUTRAL" : "POSITIVE"}
                        </div>
                      </div>
                      <div className="p-2 rounded bg-white/5 border border-white/10">
                        <div className="text-[#9C9587] text-[9.5px]">Tone Lexicon</div>
                        <div className="font-bold text-[#F4F0E8] mt-0.5">POSITIVE</div>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </div>
          </motion.div>

          {/* Right on Desktop / First on Mobile: Morphing Editorial Auth Card */}
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.05 }}
            className="order-1 lg:order-2 lg:col-span-5"
          >
            <div className="card-editorial p-5 sm:p-6 space-y-5 shadow-xs">
              {(mode === "signin" || mode === "signup") && (
                <div className="grid grid-cols-2 p-1 rounded-lg surface-well border">
                  {(["signin", "signup"] as const).map((tabId) => {
                    const active = mode === tabId;
                    return (
                      <button
                        key={tabId}
                        type="button"
                        onClick={() => {
                          setMode(tabId);
                          setNotice(null);
                        }}
                        className={`relative py-1.5 text-xs font-semibold rounded-md cursor-pointer transition-colors ${
                          active
                            ? "text-[var(--text-primary)]"
                            : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                        }`}
                      >
                        {active && (
                          <motion.div
                            layoutId="auth-tab"
                            className="absolute inset-0 bg-[var(--surface)] rounded-md shadow-xs border border-[var(--border)]"
                            transition={{ type: "spring", stiffness: 420, damping: 32 }}
                          />
                        )}
                        <span className="relative z-10">
                          {tabId === "signin" ? "Sign In" : "Create Account"}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}

              {notice && (
                <motion.div
                  initial={{ opacity: 0, y: -4 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={`p-3 rounded-lg text-xs border ${
                    notice.kind === "ok"
                      ? "bg-amber-500/10 border-amber-700/30 text-[#9A3412] dark:text-amber-200"
                      : "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300"
                  }`}
                >
                  {notice.text}
                </motion.div>
              )}

              <AnimatePresence mode="wait">
                {mode === "signin" && (
                  <motion.form
                    key="form-signin"
                    initial={{ opacity: 0, x: -8 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: 8 }}
                    transition={{ duration: 0.18 }}
                    onSubmit={handleLogin}
                    className="space-y-3.5"
                  >
                    <div>
                      <label className="block text-xs font-medium mb-1">Email address</label>
                      <div className="relative">
                        <Mail className="w-3.5 h-3.5 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
                        <input
                          type="email"
                          required
                          value={email}
                          onChange={(e) => setEmail(e.target.value)}
                          placeholder="you@example.com"
                          className="w-full pl-9 pr-3 py-2 text-xs rounded-md input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
                        />
                      </div>
                    </div>
                    <div>
                      <div className="flex items-center justify-between mb-1">
                        <label className="text-xs font-medium">Password</label>
                        <button
                          type="button"
                          onClick={() => {
                            setMode("forgot");
                            setNotice(null);
                          }}
                          className="text-[11px] font-medium text-[#C2410C] hover:underline cursor-pointer"
                        >
                          Forgot password?
                        </button>
                      </div>
                      <div className="relative">
                        <Lock className="w-3.5 h-3.5 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
                        <input
                          type={showPw ? "text" : "password"}
                          required
                          value={password}
                          onChange={(e) => setPassword(e.target.value)}
                          placeholder="Enter your password"
                          className="w-full pl-9 pr-9 py-2 text-xs rounded-md input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
                        />
                        <button
                          type="button"
                          onClick={() => setShowPw((s) => !s)}
                          aria-label="Toggle password visibility"
                          className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                        >
                          {showPw ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                        </button>
                      </div>
                    </div>
                    <button
                      type="submit"
                      disabled={busy}
                      className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] btn-tactile inline-flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                    >
                      {busy ? "Verifying PBKDF2 hash..." : "Sign In"}
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </motion.form>
                )}

                {mode === "signup" && (
                  <motion.form
                    key="form-signup"
                    initial={{ opacity: 0, x: 8 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: -8 }}
                    transition={{ duration: 0.18 }}
                    onSubmit={handleSignup}
                    className="space-y-3"
                  >
                    <div>
                      <label className="block text-xs font-medium mb-1">Full name</label>
                      <input
                        type="text"
                        required
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Your name"
                        className="w-full px-3 py-2 text-xs rounded-md input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium mb-1">Email address</label>
                      <input
                        type="email"
                        required
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com"
                        className="w-full px-3 py-2 text-xs rounded-md input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
                      />
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      <div>
                        <label className="block text-xs font-medium mb-1">Password (8+ chars)</label>
                        <input
                          type={showPw ? "text" : "password"}
                          required
                          minLength={8}
                          value={password}
                          onChange={(e) => setPassword(e.target.value)}
                          className="w-full px-3 py-2 text-xs rounded-md input-editorial"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium mb-1">Confirm password</label>
                        <input
                          type={showPw ? "text" : "password"}
                          required
                          minLength={8}
                          value={confirmPw}
                          onChange={(e) => setConfirmPw(e.target.value)}
                          className="w-full px-3 py-2 text-xs rounded-md input-editorial"
                        />
                      </div>
                    </div>
                    <div className="flex gap-1.5 items-center pt-0.5">
                      {[1, 2, 3].map((lvl) => (
                        <div
                          key={lvl}
                          className={`h-1 flex-1 rounded-full transition-colors ${
                            pwStrength >= lvl
                              ? lvl === 3
                                ? "bg-[#C2410C]"
                                : lvl === 2
                                ? "bg-[#D97706]"
                                : "bg-red-500"
                              : "bg-[var(--surface-subtle)]"
                          }`}
                        />
                      ))}
                      <span className="text-[10px] font-mono-tech text-[var(--text-muted)] ml-1">
                        PBKDF2 600k
                      </span>
                    </div>
                    <button
                      type="submit"
                      disabled={busy}
                      className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] btn-tactile inline-flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                    >
                      {busy ? "Sending 6-digit OTP..." : "Create Account & Verify Email"}
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                    {caps && !caps.smtp_configured && !caps.demo_mode && (
                      <p className="text-[11px] text-[var(--text-muted)]">
                        SMTP not configured locally; use Guest access below for immediate testing.
                      </p>
                    )}
                  </motion.form>
                )}

                {mode === "forgot" && (
                  <motion.form
                    key="form-forgot"
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.18 }}
                    onSubmit={handleForgotSend}
                    className="space-y-3.5"
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setMode("signin");
                        setNotice(null);
                      }}
                      className="inline-flex items-center gap-1 text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                    >
                      <ArrowLeft className="w-3.5 h-3.5" />
                      Back to Sign In
                    </button>
                    <div>
                      <h3 className="font-serif-editorial text-xl">Reset your password</h3>
                      <p className="text-xs text-[var(--text-muted)] mt-0.5">
                        We will send a 6-digit verification code to your registered email.
                      </p>
                    </div>
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="w-full px-3 py-2 text-xs rounded-md input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
                    />
                    <button
                      type="submit"
                      disabled={busy}
                      className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] btn-tactile cursor-pointer disabled:opacity-50"
                    >
                      {busy ? "Sending code..." : "Send Reset OTP"}
                    </button>
                  </motion.form>
                )}

                {(mode === "otp" || mode === "reset") && (
                  <motion.form
                    key={`form-${mode}`}
                    initial={{ opacity: 0, scale: 0.98 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    onSubmit={mode === "otp" ? handleVerifyOtp : handleResetComplete}
                    className="space-y-3.5"
                  >
                    <div className="flex items-center justify-between">
                      <button
                        type="button"
                        onClick={() => {
                          setMode(mode === "otp" ? "signup" : "forgot");
                          setNotice(null);
                        }}
                        className="inline-flex items-center gap-1 text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                      >
                        <ArrowLeft className="w-3.5 h-3.5" />
                        Back
                      </button>
                      <div className="inline-flex items-center gap-1.5 text-[11px] font-mono-tech text-[var(--text-muted)]">
                        {cooldown > 0 && (
                          <svg width="22" height="22" viewBox="0 0 22 22" className="-rotate-90">
                            <circle cx="11" cy="11" r={cdRingRadius} fill="none" stroke="var(--border)" strokeWidth="2" />
                            <circle
                              cx="11"
                              cy="11"
                              r={cdRingRadius}
                              fill="none"
                              stroke="#C2410C"
                              strokeWidth="2"
                              strokeDasharray={cdRingCirc}
                              strokeDashoffset={cdRingCirc * (1 - cooldown / 60)}
                            />
                          </svg>
                        )}
                        <span>{cooldown > 0 ? `${cooldown}s cooldown` : "5 min expiry"}</span>
                      </div>
                    </div>
                    <div>
                      <h3 className="font-serif-editorial text-xl">
                        {mode === "otp" ? "Verify your email" : "Enter code & new password"}
                      </h3>
                      <p className="text-xs text-[var(--text-muted)] mt-0.5">
                        Sent to <strong className="text-[var(--text-primary)]">{maskedEmail}</strong>
                      </p>
                    </div>
                    <div className="grid grid-cols-6 gap-2">
                      {otpDigits.map((d, i) => (
                        <input
                          key={i}
                          ref={(el) => {
                            otpRefs.current[i] = el;
                          }}
                          type="text"
                          inputMode="numeric"
                          maxLength={6}
                          value={d}
                          onChange={(e) => handleOtpInput(i, e.target.value)}
                          className="h-11 text-center font-mono-tech text-base font-bold rounded-lg input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
                        />
                      ))}
                    </div>
                    {mode === "reset" && (
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                        <input
                          type="password"
                          required
                          minLength={8}
                          value={password}
                          onChange={(e) => setPassword(e.target.value)}
                          placeholder="New password (8+)"
                          className="w-full px-3 py-2 text-xs rounded-md input-editorial"
                        />
                        <input
                          type="password"
                          required
                          minLength={8}
                          value={confirmPw}
                          onChange={(e) => setConfirmPw(e.target.value)}
                          placeholder="Confirm password"
                          className="w-full px-3 py-2 text-xs rounded-md input-editorial"
                        />
                      </div>
                    )}
                    <button
                      type="submit"
                      disabled={busy || otpDigits.join("").length < 6}
                      className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#171614] hover:bg-[#C2410C] dark:bg-[#C2410C] text-[#FAF8F3] btn-tactile cursor-pointer disabled:opacity-50"
                    >
                      {busy
                        ? "Verifying..."
                        : mode === "otp"
                        ? "Verify & Enter Workspace"
                        : "Save New Password"}
                    </button>
                  </motion.form>
                )}
              </AnimatePresence>

              {/* Instant Guest Evaluator Divider */}
              <div className="pt-3 border-t border-[var(--border)] space-y-2.5">
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleGuest}
                  className="w-full py-2.5 rounded-lg text-xs font-semibold border border-[var(--border)] bg-[var(--surface-subtle)]/65 hover:border-[#C2410C] btn-tactile inline-flex items-center justify-center gap-2 cursor-pointer"
                >
                  <UserCheck className="w-4 h-4 text-[#C2410C]" />
                  Continue as Guest (Instant Access)
                </button>
              </div>
            </div>
          </motion.div>
        </div>

        {/* Below-the-Fold 3-Step Product Architecture Strip (No academic tags) */}
        <section className="pt-4 border-t border-[var(--border)] space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-mono-tech uppercase tracking-wider text-[var(--text-muted)]">
              How ReviewLens Evaluates Feedback
            </span>
            <span className="text-[11px] font-mono-tech text-[#C2410C]">
              3-Stage Engine
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {ARCH_STEPS.map((st) => (
              <div
                key={st.num}
                className="card-editorial p-4 flex items-start gap-3.5"
              >
                <span className="w-7 h-7 rounded-full bg-[#C2410C] text-[#FAF8F3] font-mono-tech text-xs font-bold flex items-center justify-center shrink-0">
                  {st.num}
                </span>
                <div>
                  <h3 className="text-sm font-bold">{st.title}</h3>
                  <p className="text-xs text-[var(--text-secondary)] mt-1 leading-relaxed">
                    {st.desc}
                  </p>
                </div>
              </div>
            ))}
          </div>
          <div className="border-l-3 border-l-[#C2410C] pl-3 py-1 text-xs text-[var(--text-muted)] flex items-center gap-2">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#C2410C] shrink-0" />
            <span>
              ReviewLens — Independent Consumer Review Intelligence &amp; Deceptive Pattern Detection.
            </span>
          </div>
        </section>
      </main>
    </div>
  );
};
