import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Check } from "lucide-react";

export const AnimatedNumber: React.FC<{
  value: number;
  decimals?: number;
  suffix?: string;
}> = ({ value, decimals = 0, suffix = "" }) => {
  const [display, setDisplay] = useState(value);

  useEffect(() => {
    const start = display;
    const diff = value - start;
    if (Math.abs(diff) < 0.001) return;
    const duration = 360;
    const t0 = performance.now();
    let raf = 0;

    const step = (now: number) => {
      const p = Math.min((now - t0) / duration, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      setDisplay(start + diff * eased);
      if (p < 1) raf = requestAnimationFrame(step);
    };

    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  return (
    <span>
      {display.toFixed(decimals)}
      {suffix}
    </span>
  );
};

export const ConfidenceRing: React.FC<{
  percent: number;
  label: string;
}> = ({ percent, label }) => {
  const clamped = Math.max(0, Math.min(100, percent));
  const radius = 16;
  const circumference = 2 * Math.PI * radius;
  const stroke =
    label === "POSITIVE"
      ? "#b45309"
      : label === "NEGATIVE"
      ? "#b91c1c"
      : "#6c665b";

  return (
    <div className="relative w-10 h-10 flex items-center justify-center shrink-0">
      <svg width="40" height="40" viewBox="0 0 40 40" className="-rotate-90">
        <circle
          cx="20"
          cy="20"
          r={radius}
          fill="none"
          stroke="currentColor"
          strokeWidth="3"
          className="text-slate-200 dark:text-slate-800"
        />
        <motion.circle
          cx="20"
          cy="20"
          r={radius}
          fill="none"
          stroke={stroke}
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{
            strokeDashoffset: circumference * (1 - clamped / 100),
          }}
          transition={{ duration: 0.45, ease: "easeOut" }}
        />
      </svg>
      <span className="absolute text-[9.5px] font-mono-tech font-bold">
        {Math.round(clamped)}
      </span>
    </div>
  );
};

const PIPELINE_STEPS = [
  "01 Normalize",
  "02 spaCy Syntax",
  "03 Clause ABSA",
  "04 ONNX + Style",
];

export const PipelineStepper: React.FC<{
  loading: boolean;
  ready: boolean;
}> = ({ loading, ready }) => {
  const [pulseStep, setPulseStep] = useState(0);

  useEffect(() => {
    if (!loading) {
      setPulseStep(ready ? 4 : 0);
      return;
    }
    setPulseStep(0);
    const id = setInterval(() => {
      setPulseStep((s) => (s + 1) % 4);
    }, 180);
    return () => clearInterval(id);
  }, [loading, ready]);

  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
      {PIPELINE_STEPS.map((name, idx) => {
        const done = !loading && ready;
        const active = loading && pulseStep === idx;
        return (
          <motion.div
            key={name}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.05 }}
            className={`px-2.5 py-1.5 rounded-lg border text-[11px] font-mono-tech flex items-center gap-2 transition-colors ${
              active
                ? "border-[#C2410C] bg-[#C2410C]/10 text-[#171614] dark:text-[#F4F0E8]"
                : done
                ? "border-[var(--border)] bg-[var(--surface)] text-[var(--text-primary)]"
                : "border-[var(--border)] text-[var(--text-muted)]"
            }`}
          >
            <span
              className={`w-5 h-5 rounded-full text-[10px] font-bold flex items-center justify-center shrink-0 ${
                done
                  ? "bg-[#C2410C] text-[#FAF8F3]"
                  : active
                  ? "bg-[#C2410C] text-[#FAF8F3] animate-pulse"
                  : "bg-[var(--surface-subtle)] text-[var(--text-muted)]"
              }`}
            >
              {done ? <Check className="w-3 h-3" /> : idx + 1}
            </span>
            <span className="truncate">{name.replace(/^\d+\s+/, "")}</span>
          </motion.div>
        );
      })}
    </div>
  );
};
