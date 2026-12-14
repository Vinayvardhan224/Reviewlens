import React, { useEffect } from "react";
import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";

interface Props {
  onDone: () => void;
}

export const IntroCurtain: React.FC<Props> = ({ onDone }) => {
  useEffect(() => {
    const id = setTimeout(onDone, 1750);
    return () => clearTimeout(id);
  }, [onDone]);

  return (
    <motion.div
      initial={{ opacity: 1 }}
      exit={{ opacity: 0, y: -16 }}
      transition={{ duration: 0.42, ease: "easeInOut" }}
      className="fixed inset-0 z-50 bg-[#F4F0E8] dark:bg-[#121110] flex flex-col items-center justify-center px-6 select-none"
    >
      <div className="max-w-xl w-full space-y-6">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="flex items-center gap-3"
        >
          <div className="w-9 h-9 rounded-lg bg-[#C2410C] text-[#FAF8F3] font-mono-tech font-bold text-sm flex items-center justify-center">
            RL
          </div>
          <span className="font-serif-editorial text-2xl text-[#171614] dark:text-[#F4F0E8]">
            ReviewLens
          </span>
        </motion.div>

        <div className="space-y-1.5 overflow-hidden">
          <motion.div
            initial={{ y: 28, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.45, delay: 0.12 }}
            className="font-serif-editorial text-3xl sm:text-5xl tracking-tight text-[#171614] dark:text-[#F4F0E8]"
          >
            Every review tells two stories.
          </motion.div>
          <motion.div
            initial={{ y: 28, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.45, delay: 0.36 }}
            className="font-serif-editorial text-3xl sm:text-5xl tracking-tight text-[#C2410C] dark:text-[#EA580C]"
          >
            Separate signal from hype.
          </motion.div>
        </div>

        {/* Animated Copper SVG Divider */}
        <svg viewBox="0 0 520 6" className="w-full h-1.5 overflow-visible">
          <motion.line
            x1="0"
            y1="3"
            x2="520"
            y2="3"
            stroke="#C2410C"
            strokeWidth="2"
            strokeDasharray="520"
            initial={{ strokeDashoffset: 520 }}
            animate={{ strokeDashoffset: 0 }}
            transition={{ duration: 0.9, delay: 0.25, ease: "easeOut" }}
          />
        </svg>

        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.45 }}
          className="flex items-center justify-between text-xs font-mono-tech text-[#6C665B]"
        >
          <span>Verify Reviews &middot; Compare Top Brands &middot; Spot Fake Hype</span>
          <button
            type="button"
            onClick={onDone}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[#D6CEC0] bg-[#FAF8F3] text-[#171614] hover:border-[#C2410C] btn-tactile cursor-pointer"
          >
            Skip
            <ArrowRight className="w-3 h-3" />
          </button>
        </motion.div>
      </div>
    </motion.div>
  );
};
