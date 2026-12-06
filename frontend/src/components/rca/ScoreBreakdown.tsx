import { motion } from "framer-motion";
import type { ScoreBreakdown as SB } from "@/lib/types";
import { ease } from "@/lib/motion";

const ROWS: { key: "temporal" | "sensor" | "maintenance" | "rules"; label: string }[] = [
  { key: "temporal", label: "Temporal relevance" },
  { key: "sensor", label: "Anomaly / sensor relevance" },
  { key: "maintenance", label: "Maintenance similarity" },
  { key: "rules", label: "Engineering rules" },
];

export function ScoreBreakdown({ b, weights, testId }: { b: SB; weights: Record<string, number>; testId: string }) {
  return (
    <div className="space-y-2" data-testid={testId}>
      {ROWS.map((r, i) => (
        <div key={r.key} className="grid grid-cols-[150px_1fr_86px] items-center gap-3 text-[11.5px]">
          <span className="truncate text-fg2">{r.label}</span>
          <div className="h-1.5 overflow-hidden rounded-full bg-elevated">
            <motion.div className="h-full rounded-full bg-fg" initial={{ width: 0 }} animate={{ width: `${b[r.key] * 100}%` }}
              transition={{ duration: 0.7, ease, delay: 0.05 * i }} />
          </div>
          <span className="num text-right text-muted"><span className="text-fg">{b[r.key].toFixed(2)}</span> × {weights[r.key]?.toFixed(2)}</span>
        </div>
      ))}
      <div className="grid grid-cols-[150px_1fr_86px] items-center gap-3 text-[11.5px]">
        <span className="text-crit">Contradiction penalty</span>
        <div className="h-1.5 overflow-hidden rounded-full bg-elevated">
          <motion.div className="h-full rounded-full bg-crit" initial={{ width: 0 }} animate={{ width: `${(1 - b.penalty_factor) * 100}%` }}
            transition={{ duration: 0.7, ease, delay: 0.25 }} />
        </div>
        <span className="num text-right text-crit">−{((1 - b.penalty_factor) * 100).toFixed(0)}%</span>
      </div>
      <p className="num pt-1 text-[11px] text-muted">
        base {b.base.toFixed(3)} × penalty {b.penalty_factor.toFixed(3)} = <span className="text-fg">{b.final.toFixed(3)}</span>
      </p>
    </div>
  );
}
