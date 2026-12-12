import React, { useState } from "react";
import { motion } from "framer-motion";
import type { DepArc, DepNode, DepTriplet } from "../types";

interface Props {
  nodes: DepNode[];
  arcs: DepArc[];
  triplets: DepTriplet[];
}

export const DependencyTreeSvg: React.FC<Props> = ({ nodes, arcs, triplets }) => {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  if (!nodes.length) {
    return (
      <div className="text-xs text-slate-500 py-4">
        No syntactic tokens parsed for this input.
      </div>
    );
  }

  const slotWidth = 76;
  const padX = 24;
  const width = Math.max(nodes.length * slotWidth + padX * 2, 420);
  const baselineY = 132;
  const height = 186;

  return (
    <div className="space-y-3">
      <div className="overflow-x-auto pb-1">
        <svg
          width={width}
          height={height}
          viewBox={`0 0 ${width} ${height}`}
          className="select-none"
          role="img"
          aria-label="spaCy Syntactic Dependency Tree"
        >
          {arcs.map((arc, i) => {
            const span = Math.max(1, arc.end - arc.start);
            const x1 = padX + arc.from_idx * slotWidth + slotWidth / 2;
            const x2 = padX + arc.to_idx * slotWidth + slotWidth / 2;
            const midX = (x1 + x2) / 2;
            const arcHeight = Math.min(98, 22 + span * 13);
            const ctrlY = baselineY - arcHeight;
            const d = `M ${x1} ${baselineY - 6} Q ${midX} ${ctrlY} ${x2} ${baselineY - 6}`;
            const isActive =
              hoverIdx === null || hoverIdx === arc.from_idx || hoverIdx === arc.to_idx;
            const isNeg = arc.label === "neg";

            return (
              <g key={`${arc.from_idx}-${arc.to_idx}-${i}`} opacity={isActive ? 1 : 0.2}>
                <motion.path
                  d={d}
                  fill="none"
                  stroke={isNeg ? "#b91c1c" : "#1e40af"}
                  strokeWidth={isNeg ? 2 : 1.5}
                  strokeDasharray="320"
                  initial={{ strokeDashoffset: 320 }}
                  animate={{ strokeDashoffset: 0 }}
                  transition={{ duration: 0.45, delay: i * 0.025 }}
                />
                <rect
                  x={midX - 18}
                  y={baselineY - arcHeight * 0.56 - 9}
                  width={36}
                  height={14}
                  rx={3}
                  fill={isNeg ? "#fef2f2" : "#eff6ff"}
                  stroke={isNeg ? "#fca5a5" : "#bfdbfe"}
                  strokeWidth={0.8}
                />
                <text
                  x={midX}
                  y={baselineY - arcHeight * 0.56 + 1}
                  textAnchor="middle"
                  fontSize="9"
                  fontWeight={600}
                  fontFamily="IBM Plex Mono, monospace"
                  fill={isNeg ? "#b91c1c" : "#1e40af"}
                >
                  {arc.label}
                </text>
              </g>
            );
          })}

          {nodes.map((node) => {
            const cx = padX + node.idx * slotWidth + slotWidth / 2;
            const highlighted = hoverIdx === node.idx;
            return (
              <g
                key={node.idx}
                onMouseEnter={() => setHoverIdx(node.idx)}
                onMouseLeave={() => setHoverIdx(null)}
                className="cursor-pointer"
              >
                <rect
                  x={cx - 32}
                  y={baselineY}
                  width={64}
                  height={24}
                  rx={5}
                  fill={
                    highlighted
                      ? "#9a3412"
                      : node.is_root
                      ? "#c2410c"
                      : "var(--surface)"
                  }
                  stroke={node.is_root ? "#c2410c" : "var(--border)"}
                  strokeWidth={1}
                />
                <text
                  x={cx}
                  y={baselineY + 15}
                  textAnchor="middle"
                  fontSize="10.5"
                  fontWeight={600}
                  fill={highlighted || node.is_root ? "#faf8f3" : "var(--text-primary)"}
                >
                  {node.text.length > 9 ? `${node.text.slice(0, 8)}..` : node.text}
                </text>
                <text
                  x={cx}
                  y={baselineY + 38}
                  textAnchor="middle"
                  fontSize="8.5"
                  fontFamily="IBM Plex Mono, monospace"
                  fill="var(--text-muted)"
                >
                  {node.pos}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {triplets.length > 0 && (
        <div className="pt-2 border-t border-[var(--border)]">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1.5">
            Extracted Grammatical Opinion-Target Links
          </div>
          <div className="flex flex-wrap gap-1.5">
            {triplets.map((tr, i) => (
              <span
                key={i}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-mono-tech border ${
                  tr.negated
                    ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-900"
                    : "surface-well text-[var(--text-primary)] border-[var(--border)]"
                }`}
              >
                <span className="font-semibold">{tr.phrase}</span>
                <span className="text-[10px] opacity-70">[{tr.relation}]</span>
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
