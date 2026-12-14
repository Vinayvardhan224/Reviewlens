import React, { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Eye,
  EyeOff,
  Lock,
  Mail,
  Moon,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Sun,
  UserCheck,
} from "lucide-react";
import {
  completePasswordReset,
  exchangeGoogleToken,
  fetchAuthCapabilities,
  loginWithEmail,
  registerWithEmailOtp,
  requestPasswordReset,
  startGuestSession,
  verifySignupOtp,
} from "../api";
import type { AuthCapabilities, AuthUser, OverviewResponse } from "../types";
import { IntroCurtain } from "./IntroCurtain";
import {
  BlurSplitText,
  DotGridBackdrop,
  MagnetWrap,
  ShinyBadge,
  SpotlightCard,
} from "./AnimatedPrimitives";

interface Props {
  dark: boolean;
  onToggleDark: () => void;
  overview: OverviewResponse | null;
  onAuthenticated: (user: AuthUser) => void;
}

type SandboxScenarioId = "mixed" | "sarcasm" | "hype";

interface SandboxToken {
  id: number;
  text: string;
  role: "target" | "neutral" | "pos" | "pivot" | "negator" | "neg" | "hype";
}

const SCENARIOS: Record<
  SandboxScenarioId,
  {
    label: string;
    ratingShown: string;
    tokens: SandboxToken[];
  }
> = {
  mixed: {
    label: "Mixed Review",
    ratingShown: "3.0★ given",
    tokens: [
      { id: 0, text: "OLED display", role: "target" },
      { id: 1, text: "is", role: "neutral" },
      { id: 2, text: "crisp", role: "pos" },
      { id: 3, text: ", but", role: "pivot" },
      { id: 4, text: "autofocus", role: "target" },
      { id: 5, text: "is", role: "neutral" },
      { id: 6, text: "not", role: "negator" },
      { id: 7, text: "reliable", role: "neg" },
    ],
  },
  sarcasm: {
    label: "Hidden Sarcasm",
    ratingShown: "1.0★ given",
    tokens: [
      { id: 0, text: "Oh", role: "neutral" },
      { id: 1, text: "wonderful", role: "pos" },
      { id: 2, text: "!", role: "pivot" },
      { id: 3, text: "Battery", role: "target" },
      { id: 4, text: "died", role: "neg" },
      { id: 5, text: "in 2 hours", role: "neutral" },
      { id: 6, text: ". Best buy", role: "pos" },
      { id: 7, text: "ever!", role: "neutral" },
    ],
  },
  hype: {
    label: "Bot Hype Trap",
    ratingShown: "5.0★ given",
    tokens: [
      { id: 0, text: "GREAT PRODUCT", role: "hype" },
      { id: 1, text: "!!", role: "hype" },
      { id: 2, text: "MUST BUY NOW", role: "hype" },
      { id: 3, text: "!!", role: "pivot" },
      { id: 4, text: "Amazing sound", role: "pos" },
      { id: 5, text: "five stars", role: "hype" },
      { id: 6, text: "best deal", role: "hype" },
      { id: 7, text: "recommended!!", role: "hype" },
    ],
  },
};

const FEATURED_COMPANIES = [
  "Sony",
  "Bose",
  "Apple",
  "Samsung",
  "Jabra",
  "Ring",
  "Roku",
  "Logitech",
  "Anker",
  "SanDisk",
];

const ARCH_STEPS = [
  {
    num: 1,
    title: "Verify Review Trust",
    desc: "Separate real pros from complaints and catch suspicious fake hype or star-rating contradictions.",
  },
  {
    num: 2,
    title: "Compare Top Brands Side-by-Side",
    desc: "Stack Sony, Bose, Apple, Samsung & 30 more companies across verified ratings and feature radar charts.",
  },
  {
    num: 3,
    title: "Batch CSV Insights & Save PDF",
    desc: "Upload bulk customer reviews or search real issues for SWOT scorecards and printable PDF reports.",
  },
];

const INTRO_SEEN_KEY = "reviewlens_intro_seen";

export const AuthGateView: React.FC<Props> = ({
  dark,
  onToggleDark,
  overview,
  onAuthenticated,
}) => {
  const [showIntro, setShowIntro] = useState<boolean>(() => {
    try {
      return sessionStorage.getItem(INTRO_SEEN_KEY) !== "1";
    } catch {
      return true;
    }
  });
  const [mode, setMode] = useState<"signin" | "signup" | "otp" | "forgot" | "reset">("signin");
  const [caps, setCaps] = useState<AuthCapabilities | null>(null);

  // Interactive 3-scenario live preview inside Carbon card
  const [scenario, setScenario] = useState<SandboxScenarioId>("mixed");
  const [activeLens, setActiveLens] = useState<"breakdown" | "signals">("breakdown");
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

    try {
      const sp = new URLSearchParams(window.location.search);
      const gToken = sp.get("google_token");
      const gError = sp.get("google_error");
      if (gError) {
        setNotice({ kind: "err", text: gError });
        sp.delete("google_error");
        const cleanUrl = `${window.location.pathname}${sp.toString() ? `?${sp.toString()}` : ""}${window.location.hash}`;
        window.history.replaceState({}, "", cleanUrl);
      } else if (gToken) {
        setBusy(true);
        exchangeGoogleToken(gToken)
          .then((res) => {
            if (res.success && res.user) {
              onAuthenticated(res.user);
            } else {
              setNotice({ kind: "err", text: res.message || "Google sign-in expired." });
            }
          })
          .catch((e: any) => setNotice({ kind: "err", text: e?.message || "Google sign-in failed." }))
          .finally(() => {
            setBusy(false);
            sp.delete("google_token");
            const cleanUrl = `${window.location.pathname}${sp.toString() ? `?${sp.toString()}` : ""}${window.location.hash}`;
            window.history.replaceState({}, "", cleanUrl);
          });
      }
    } catch {
      // ignore URL parsing errors
    }
  }, [onAuthenticated]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const id = setTimeout(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearTimeout(id);
  }, [cooldown]);

  const finishIntro = () => {
    setShowIntro(false);
    try {
      sessionStorage.setItem(INTRO_SEEN_KEY, "1");
    } catch {
      // ignore storage issues
    }
  };

  const toggleSandboxToken = (id: number) => {
    setMutedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const switchScenario = (next: SandboxScenarioId) => {
    setScenario(next);
    setMutedIds([]);
  };

  // Compute responsive live preview state for whichever scenario + muted tokens are active
  const preview = (() => {
    if (scenario === "mixed") {
      const notActive = !mutedIds.includes(6);
      const crispActive = !mutedIds.includes(2);
      const reliableActive = !mutedIds.includes(7);
      const bar1Label = "Display & Visuals";
      const bar1Pct = crispActive ? 92 : 50;
      const bar2Label = "Camera & Optics";
      const bar2Pct = !reliableActive ? 48 : notActive ? 14 : 88;
      const verdict =
        !reliableActive && crispActive
          ? "POSITIVE"
          : !notActive && reliableActive
          ? "POSITIVE"
          : crispActive && notActive
          ? "MIXED / NEG"
          : "NEUTRAL";
      const botRisk = 7;
      return {
        bar1Label,
        bar1Pct,
        bar2Label,
        bar2Pct,
        verdict,
        botRisk,
        contextSignal: verdict,
        phraseSignal: notActive ? "NEUTRAL" : "POSITIVE",
        toneSignal: "POSITIVE",
        note: notActive
          ? "Click 'not' or 'crisp' to see how mixed contrast flips."
          : "Negation muted — Camera praise score shifts to positive.",
      };
    }

    if (scenario === "sarcasm") {
      const diedActive = !mutedIds.includes(4);
      const wonderfulActive = !mutedIds.includes(1);
      const bestBuyActive = !mutedIds.includes(6);
      const hypeCount = (wonderfulActive ? 1 : 0) + (bestBuyActive ? 1 : 0);
      const verdict = diedActive ? "NEGATIVE (SARCASM)" : hypeCount > 0 ? "POSITIVE" : "NEUTRAL";
      const bar1Pct = diedActive ? 12 : 65;
      const bar2Pct = diedActive && hypeCount > 0 ? 86 : 18;
      return {
        bar1Label: "Battery Experience",
        bar1Pct,
        bar2Label: "Rating Contradiction Alert",
        bar2Pct,
        verdict,
        botRisk: 18,
        contextSignal: diedActive ? "NEGATIVE" : "POSITIVE",
        phraseSignal: diedActive ? "NEGATIVE" : "NEUTRAL",
        toneSignal: hypeCount > 0 ? "MISLED POSITIVE" : "NEUTRAL",
        note: diedActive
          ? "Tone words looked positive, while context caught 2-hour battery failure."
          : "Battery failure muted — surface praise takes over.",
      };
    }

    // "hype"
    const activeHypeCount = [0, 1, 2, 5, 6, 7].filter((id) => !mutedIds.includes(id)).length;
    const botRisk = Math.max(16, Math.round((activeHypeCount / 6) * 88));
    const verdict = botRisk >= 55 ? "LIKELY BOT / HYPE" : botRisk >= 35 ? "BORDERLINE" : "HUMAN SOUNDING";
    return {
      bar1Label: "Authentic Detail",
      bar1Pct: !mutedIds.includes(4) ? Math.min(82, 22 + (6 - activeHypeCount) * 12) : 20,
      bar2Label: "Repetitive Hype Risk",
      bar2Pct: botRisk,
      verdict,
      botRisk,
      contextSignal: "OVER-POSITIVE",
      phraseSignal: botRisk >= 55 ? "TEMPLATE" : "NATURAL",
      toneSignal: "EXTREME",
      note:
        botRisk >= 55
          ? "ALL-CAPS hype + repeated phrases trigger Authenticity Shield."
          : "Hype bursts muted — review reads closer to normal buyer praise.",
    };
  })();

  const pwStrength = (() => {
    let score = 0;
    if (password.length >= 8) score++;
    if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score++;
    if (/\d/.test(password) || /[^A-Za-z0-9]/.test(password)) score++;
    return score;
  })();

  const pwStrengthLabel = pwStrength === 3 ? "Strong" : pwStrength === 2 ? "Medium" : password ? "Weak" : "8+ chars";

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

  const handleResendCode = async () => {
    if (cooldown > 0 || busy) return;
    setBusy(true);
    setNotice(null);
    try {
      if (mode === "otp") {
        const res = await registerWithEmailOtp({
          name,
          email,
          password,
          confirm_password: confirmPw,
        });
        if (res.success) {
          setCooldown(res.cooldown_seconds || 60);
          setNotice({ kind: "ok", text: res.message || "Fresh code sent." });
        } else {
          if (res.cooldown_seconds) setCooldown(res.cooldown_seconds);
          setNotice({ kind: "err", text: res.message });
        }
      } else if (mode === "reset") {
        const res = await requestPasswordReset(email);
        if (res.success) {
          setCooldown(res.cooldown_seconds || 60);
          setNotice({ kind: "ok", text: res.message });
        } else {
          if (res.cooldown_seconds) setCooldown(res.cooldown_seconds);
          setNotice({ kind: "err", text: res.message });
        }
      }
    } catch (err: any) {
      setNotice({ kind: "err", text: err?.message || "Could not resend code." });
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

  const handleOtpKeyDown = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Backspace" && !otpDigits[idx] && idx > 0) {
      otpRefs.current[idx - 1]?.focus();
    }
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
  const totalProducts = overview?.corpus?.total_products || 64;
  const cdRingRadius = 9;
  const cdRingCirc = 2 * Math.PI * cdRingRadius;
  const currentScenario = SCENARIOS[scenario];

  return (
    <div className="min-h-screen flex flex-col relative overflow-x-hidden">
      {/* React Bits Architectural Dot Grid & MotionSites Radial Aura */}
      <DotGridBackdrop />

      <AnimatePresence>
        {showIntro && <IntroCurtain onDone={finishIntro} />}
      </AnimatePresence>

      {/* Clean Standalone Product Header */}
      <header className="h-14 border-b surface-chrome px-4 md:px-8 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-md bg-[#C2410C] text-[#FAF8F3] font-mono-tech font-bold text-xs flex items-center justify-center">
            RL
          </div>
          <span className="font-serif-editorial text-lg tracking-tight">ReviewLens</span>
          <span className="hidden sm:inline-block text-[10px] font-mono-tech uppercase px-1.5 py-0.5 rounded border border-[var(--border)] text-[var(--text-muted)]">
            Consumer Intelligence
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
          {/* Left on Desktop / Second on Mobile: Interactive Showcase & Trusted Brands */}
          <motion.div
            initial={{ opacity: 0, x: -12 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.35 }}
            className="order-2 lg:order-1 lg:col-span-7 space-y-5"
          >
            <div className="space-y-3">
              <ShinyBadge>
                <span className="w-1.5 h-1.5 rounded-full bg-[#C2410C] animate-pulse" />
                {totalReviews.toLocaleString()}+ REAL REVIEWS &middot; {totalProducts} PRODUCTS &middot; 34 BRANDS
              </ShinyBadge>
              <h1 className="font-serif-editorial text-3xl sm:text-[2.75rem] tracking-tight leading-[1.08]">
                <BlurSplitText text="Spot real buyer truth before you click Buy." delay={0.05} staggerMs={34} />
              </h1>
              <p className="text-sm sm:text-base text-[var(--text-secondary)] max-w-xl leading-relaxed">
                Separate genuine feature praise from recurring defects, flag repetitive bot hype, and compare top electronics brands side by side.
              </p>
            </div>

            {/* Bento Grid: 2 Spotlight Metric Tiles + 3-Scenario Deep Carbon Interactive Preview */}
            <div className="grid grid-cols-2 gap-3">
              <SpotlightCard className="card-editorial motion-card-lift">
                <div className="p-4 flex flex-col justify-between h-full">
                  <div className="flex items-center justify-between text-[10px] font-mono-tech text-[var(--text-muted)]">
                    <span>01 / VERIFIED REVIEWS</span>
                    <span className="w-1.5 h-1.5 rounded-full bg-[#C2410C]" />
                  </div>
                  <div className="font-serif-editorial text-3xl sm:text-[2rem] tracking-tight mt-1.5">
                    {totalReviews.toLocaleString()}+
                  </div>
                  <div className="text-[11px] text-[var(--text-muted)] mt-0.5">
                    Across {totalProducts} products &amp; 34 top companies
                  </div>
                </div>
              </SpotlightCard>

              <SpotlightCard className="card-editorial motion-card-lift">
                <div className="p-4 flex flex-col justify-between h-full">
                  <div className="flex items-center justify-between text-[10px] font-mono-tech text-[var(--text-muted)]">
                    <span>02 / TRUST &amp; BOT SHIELD</span>
                    <span className="text-[#B45309] dark:text-[#F59E0B] font-semibold">LIVE</span>
                  </div>
                  <div className="font-serif-editorial text-3xl sm:text-[2rem] tracking-tight mt-1.5">
                    94.8%
                  </div>
                  <div className="text-[11px] text-[var(--text-muted)] mt-0.5">
                    Flags paid hype &amp; star-rating mismatches
                  </div>
                </div>
              </SpotlightCard>

              {/* Interactive Carbon & Copper 3-Scenario Showcase Card */}
              <SpotlightCard
                spotlightColor="rgba(245, 158, 11, 0.14)"
                radius={320}
                className="col-span-2 card-carbon overflow-hidden"
              >
                <div className="p-5 sm:p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-mono-tech font-semibold text-[#F59E0B] tracking-wider inline-flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5" />
                    03 / TRY LIVE PREVIEW — CLICK WORDS OR SCENARIO
                  </span>
                  <div className="flex gap-1 bg-white/5 p-0.5 rounded-md border border-white/10">
                    {(
                      [
                        { id: "breakdown", label: "Breakdown", icon: Cpu },
                        { id: "signals", label: "3 Checks", icon: ShieldCheck },
                      ] as const
                    ).map((l) => {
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

                {/* Scenario Switcher Pills */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap gap-1.5">
                    {(Object.keys(SCENARIOS) as SandboxScenarioId[]).map((sid) => {
                      const active = scenario === sid;
                      return (
                        <button
                          key={sid}
                          type="button"
                          onClick={() => switchScenario(sid)}
                          className={`px-2.5 py-1 rounded-full text-[10.5px] font-mono-tech border cursor-pointer transition-colors ${
                            active
                              ? "bg-[#C2410C] text-[#FAF8F3] border-[#C2410C]"
                              : "bg-white/5 text-[#D6D0C4] border-white/15 hover:border-[#F59E0B]"
                          }`}
                        >
                          {SCENARIOS[sid].label}
                        </button>
                      );
                    })}
                  </div>
                  <span className="text-[10.5px] font-mono-tech text-[#9C9587]">
                    {currentScenario.ratingShown} &middot; {preview.botRisk}% bot risk
                  </span>
                </div>

                {/* Clickable Tokens Inside Carbon Card */}
                <div className="flex flex-wrap items-center gap-1.5 bg-white/5 border border-white/10 rounded-lg p-3">
                  {currentScenario.tokens.map((t) => {
                    const muted = mutedIds.includes(t.id);
                    const interactive = t.role !== "pivot";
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
                            : t.role === "negator" || t.role === "neg" || t.role === "hype"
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
                  {activeLens === "breakdown" ? (
                    <motion.div
                      key={`lens-bd-${scenario}`}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.16 }}
                      className="space-y-2.5"
                    >
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
                        <div className="p-2.5 rounded-lg bg-white/5 border border-white/10 space-y-1.5">
                          <div className="flex justify-between font-mono-tech text-[10.5px] text-[#D6D0C4]">
                            <span>{preview.bar1Label}</span>
                            <span className="text-amber-300 font-semibold">{preview.bar1Pct}%</span>
                          </div>
                          <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
                            <motion.div
                              className="h-full bg-[#D97706]"
                              animate={{ width: `${preview.bar1Pct}%` }}
                              transition={{ type: "spring", stiffness: 260, damping: 24 }}
                            />
                          </div>
                        </div>
                        <div className="p-2.5 rounded-lg bg-white/5 border border-white/10 space-y-1.5">
                          <div className="flex justify-between font-mono-tech text-[10.5px] text-[#D6D0C4]">
                            <span>{preview.bar2Label}</span>
                            <span className="text-[#F59E0B] font-semibold">
                              {preview.bar2Pct}% ({preview.verdict})
                            </span>
                          </div>
                          <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
                            <motion.div
                              className="h-full bg-[#C2410C]"
                              animate={{ width: `${preview.bar2Pct}%` }}
                              transition={{ type: "spring", stiffness: 260, damping: 24 }}
                            />
                          </div>
                        </div>
                      </div>
                      <div className="text-[11px] font-mono-tech text-[#9C9587]">
                        {preview.note}
                      </div>
                    </motion.div>
                  ) : (
                    <motion.div
                      key={`lens-sig-${scenario}`}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.16 }}
                      className="grid grid-cols-3 gap-2 text-[11px] font-mono-tech text-center"
                    >
                      <div className="p-2 rounded bg-white/5 border border-white/10">
                        <div className="text-[#9C9587] text-[9.5px]">Deep Context AI</div>
                        <div className="font-bold text-[#F59E0B] mt-0.5 truncate">{preview.contextSignal}</div>
                      </div>
                      <div className="p-2 rounded bg-white/5 border border-white/10">
                        <div className="text-[#9C9587] text-[9.5px]">Phrase Pattern</div>
                        <div className="font-bold text-[#F4F0E8] mt-0.5 truncate">{preview.phraseSignal}</div>
                      </div>
                      <div className="p-2 rounded bg-white/5 border border-white/10">
                        <div className="text-[#9C9587] text-[9.5px]">Tone Check</div>
                        <div className="font-bold text-[#F4F0E8] mt-0.5 truncate">{preview.toneSignal}</div>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
                </div>
              </SpotlightCard>
            </div>

            {/* Companies Covered Trust Strip */}
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="font-mono-tech text-[var(--text-muted)] mr-1">
                Brands inside:
              </span>
              {FEATURED_COMPANIES.map((brand) => (
                <span
                  key={brand}
                  className="px-2 py-0.5 rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text-secondary)] font-medium"
                >
                  {brand}
                </span>
              ))}
              <span className="font-mono-tech text-[#C2410C] font-semibold px-1.5">
                +24 more
              </span>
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
                      {busy ? "Signing in..." : "Sign In"}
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
                        <div className="relative">
                          <input
                            type={showPw ? "text" : "password"}
                            required
                            minLength={8}
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            className="w-full pl-3 pr-8 py-2 text-xs rounded-md input-editorial"
                          />
                          <button
                            type="button"
                            onClick={() => setShowPw((s) => !s)}
                            aria-label="Toggle password visibility"
                            className="absolute right-2 top-1/2 -translate-y-1/2 text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                          >
                            {showPw ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                          </button>
                        </div>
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
                      <span className="text-[10px] font-mono-tech text-[var(--text-muted)] ml-1 w-14 text-right">
                        {pwStrengthLabel}
                      </span>
                    </div>
                    <button
                      type="submit"
                      disabled={busy}
                      className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-[#FAF8F3] btn-tactile inline-flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                    >
                      {busy ? "Sending 6-digit code..." : "Create Account & Verify Email"}
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                    {caps && !caps.smtp_configured && !caps.demo_mode && (
                      <p className="text-[11px] text-[var(--text-muted)]">
                        Email OTP isn&apos;t set up on this host yet; use Guest access below for instant testing.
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
                        Wrong email? Go back
                      </button>
                      <div className="inline-flex items-center gap-1.5 text-[11px] font-mono-tech text-[var(--text-muted)]">
                        {cooldown > 0 ? (
                          <>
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
                            <span>{cooldown}s cooldown</span>
                          </>
                        ) : (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={handleResendCode}
                            className="text-[#C2410C] font-semibold hover:underline cursor-pointer disabled:opacity-50"
                          >
                            Resend code
                          </button>
                        )}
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
                          onKeyDown={(e) => handleOtpKeyDown(i, e)}
                          className="h-11 text-center font-mono-tech text-base font-bold rounded-lg input-editorial focus:outline-none focus:ring-2 focus:ring-[#C2410C]"
                        />
                      ))}
                    </div>
                    <p className="text-[11px] text-[var(--text-muted)]">
                      Check Spam/Junk if it doesn&apos;t arrive within 30s, or confirm there are no typos in your address.
                    </p>
                    {mode === "reset" && (
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                        <div className="relative">
                          <input
                            type={showPw ? "text" : "password"}
                            required
                            minLength={8}
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            placeholder="New password (8+)"
                            className="w-full pl-3 pr-8 py-2 text-xs rounded-md input-editorial"
                          />
                          <button
                            type="button"
                            onClick={() => setShowPw((s) => !s)}
                            aria-label="Toggle password visibility"
                            className="absolute right-2 top-1/2 -translate-y-1/2 text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                          >
                            {showPw ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                          </button>
                        </div>
                        <input
                          type={showPw ? "text" : "password"}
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

              {/* Google OAuth & Instant Guest Evaluator Divider */}
              <div className="pt-3 border-t border-[var(--border)] space-y-2">
                {caps?.google_oauth_configured ? (
                  <a
                    href="/api/v2/auth/google/start"
                    className="w-full py-2.5 rounded-lg text-xs font-semibold border border-[var(--border)] bg-[var(--surface)] hover:border-[#C2410C] btn-tactile inline-flex items-center justify-center gap-2 cursor-pointer text-[var(--text-primary)]"
                  >
                    <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
                      <path fill="#EA4335" d="M12 10.2v3.9h5.5c-.24 1.25-.96 2.31-2.05 3.02l3.31 2.57c1.93-1.78 3.04-4.4 3.04-7.5 0-.72-.06-1.41-.19-2.09H12z"/>
                      <path fill="#34A853" d="M12 22c2.7 0 4.96-.89 6.61-2.41l-3.31-2.57c-.92.62-2.1.99-3.3.99-2.54 0-4.69-1.71-5.46-4.01H3.12v2.65C4.76 19.91 8.12 22 12 22z"/>
                      <path fill="#4A90E2" d="M6.54 14c-.2-.6-.31-1.24-.31-1.9s.11-1.3.31-1.9V7.55H3.12C2.41 8.96 2 10.44 2 12s.41 3.04 1.12 4.45L6.54 14z"/>
                      <path fill="#FBBC05" d="M12 5.99c1.47 0 2.79.51 3.83 1.5l2.87-2.87C16.95 2.99 14.7 2 12 2 8.12 2 4.76 4.09 3.12 7.55l3.42 2.65C7.31 7.7 9.46 5.99 12 5.99z"/>
                    </svg>
                    Continue with Google
                  </a>
                ) : (
                  <button
                    type="button"
                    onClick={() =>
                      setNotice({
                        kind: "ok",
                        text: "Google Sign-In activates automatically once GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are set in .env or host secrets.",
                      })
                    }
                    className="w-full py-2 rounded-lg text-[11px] font-medium border border-dashed border-[var(--border)] text-[var(--text-muted)] hover:border-[#C2410C] hover:text-[var(--text-primary)] inline-flex items-center justify-center gap-2 cursor-pointer"
                  >
                    Continue with Google (Browser OAuth)
                  </button>
                )}
                <MagnetWrap>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleGuest}
                    className="w-full py-2.5 rounded-full text-xs font-semibold border border-[var(--border)] border-t-[#C2410C]/40 bg-[var(--surface-subtle)]/75 hover:border-[#C2410C] btn-tactile inline-flex items-center justify-center gap-2 cursor-pointer"
                  >
                    <UserCheck className="w-4 h-4 text-[#C2410C]" />
                    Continue as Guest (Instant Access)
                  </button>
                </MagnetWrap>
              </div>
            </div>
          </motion.div>
        </div>

        {/* Below-the-Fold 3-Step Product Workflow Strip */}
        <section className="pt-4 border-t border-[var(--border)] space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-mono-tech uppercase tracking-wider text-[var(--text-muted)]">
              Inside Your ReviewLens Workspace
            </span>
            <span className="text-[11px] font-mono-tech text-[#C2410C]">
              3 Core Workflows
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {ARCH_STEPS.map((st, idx) => (
              <motion.div
                key={st.num}
                initial={{ opacity: 0, y: 12 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.25 }}
                transition={{ duration: 0.4, delay: idx * 0.06, ease: [0.22, 1, 0.36, 1] }}
              >
                <SpotlightCard className="card-editorial motion-card-lift h-full">
                  <div className="p-4 flex items-start gap-3.5">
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
                </SpotlightCard>
              </motion.div>
            ))}
          </div>
          <div className="border-l-3 border-l-[#C2410C] pl-3 py-1 text-xs text-[var(--text-muted)] flex items-center gap-2">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#C2410C] shrink-0" />
            <span>
              ReviewLens — Independent Consumer Review Intelligence &amp; Authenticity Verification.
            </span>
          </div>
        </section>
      </main>
    </div>
  );
};
