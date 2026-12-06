import { motion } from "framer-motion";
import type { LineageStep } from "@/lib/types";
import { fadeUp, stagger } from "@/lib/motion";

export function LineageList({ steps, testId = "lineage-list" }: { steps: LineageStep[]; testId?: string }) {
  return (
    <motion.ol variants={stagger(0.07)} initial="hidden" animate="show" className="relative" data-testid={testId}>
      <span className="absolute bottom-4 left-[13px] top-4 w-px bg-line" aria-hidden />
      {steps.map((s, i) => (
        <motion.li key={`${s.step}-${i}`} variants={fadeUp} className="relative flex gap-4 py-2.5">
          <span className="num relative z-10 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-line bg-surface text-[10.5px] text-fg2">{i + 1}</span>
          <div className="min-w-0 pt-0.5">
            <div className="flex flex-wrap items-center gap-3">
              <span className="num text-[12.5px] text-fg">{s.step}</span>
              <span className="num text-[10.5px] text-muted">{s.rows_in.toLocaleString()} → {s.rows_out.toLocaleString()} rows</span>
            </div>
            <p className="mt-0.5 text-[12.5px] leading-relaxed text-fg2">{s.detail}</p>
          </div>
        </motion.li>
      ))}
    </motion.ol>
  );
}

export function ContributionBars({ contributions, names, testId }: { contributions: Record<string, number>; names?: Record<string, string>; testId: string }) {
  const entries = Object.entries(contributions);
  if (!entries.length) return <p className="text-[12.5px] text-muted">No flagged points — no contributions to report.</p>;
  return (
    <motion.ul variants={stagger(0.05)} initial="hidden" animate="show" className="space-y-3" data-testid={testId}>
      {entries.map(([k, v], i) => (
        <motion.li key={k} variants={fadeUp}>
          <div className="flex items-center justify-between text-[12.5px]">
            <span className="text-fg">{names?.[k] ?? k}</span><span className="num text-fg2">{(v * 100).toFixed(1)}%</span>
          </div>
          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-elevated">
            <motion.div className={i === 0 ? "h-full bg-fg" : "h-full bg-fg2/60"} initial={{ width: 0 }} animate={{ width: `${v * 100}%` }} transition={{ duration: 0.8, delay: 0.05 * i, ease: [0.22, 1, 0.36, 1] }} />
          </div>
        </motion.li>
      ))}
    </motion.ul>
  );
}
