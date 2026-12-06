import { motion } from "framer-motion";
import { Check, X } from "lucide-react";
import type { Hypothesis } from "@/lib/types";
import { cn } from "@/lib/utils";
import { fadeUp } from "@/lib/motion";
import { OriginTag } from "./OriginTag";

export function HypothesisCard({ hypothesis: h, rank, selected, onSelect }: {
  hypothesis: Hypothesis; rank: number; selected: boolean; onSelect: (id: string | null) => void;
}) {
  return (
    <motion.button
      variants={fadeUp}
      type="button"
      onClick={() => onSelect(selected ? null : h.id)}
      aria-pressed={selected}
      data-testid={`hypothesis-card-${h.id}`}
      className="relative w-full rounded-lg border border-line bg-card p-4 text-left transition-colors duration-200 hover:bg-elevated"
    >
      {selected && (
        <motion.span layoutId="hypothesis-selected" className="absolute inset-0 rounded-lg border border-fg/70" transition={{ type: "spring", stiffness: 420, damping: 36 }} />
      )}
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <span className="num mt-0.5 text-[11px] text-muted">H{rank}</span>
          <div className="min-w-0">
            <h4 className="text-[14.5px] font-medium leading-snug text-fg">{h.title}</h4>
            <p className="mt-0.5 text-[12px] text-muted">{h.component}</p>
          </div>
        </div>
        <div className="text-right">
          <div className="num text-[20px] font-semibold leading-none text-fg">{Math.round(h.prior_score * 100)}<span className="text-[11px] text-muted">%</span></div>
        </div>
      </div>
      <p className="mt-3 text-[12.5px] leading-relaxed text-fg2">{h.mechanism}</p>
      <div className="mt-4 h-1 w-full overflow-hidden rounded-full bg-elevated">
        <motion.div
          className="h-full rounded-full bg-fg"
          initial={{ width: 0 }}
          animate={{ width: `${h.prior_score * 100}%` }}
          transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1], delay: 0.1 * rank }}
        />
      </div>
      <div className="mt-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-3 font-mono text-[11px]">
          <span className={cn("flex items-center gap-1 text-ok")}><Check className="h-3 w-3" />{h.supporting_evidence_ids.length}</span>
          <span className="flex items-center gap-1 text-crit"><X className="h-3 w-3" />{h.contradicting_evidence_ids.length}</span>
          <span className="num text-muted">{h.id}</span>
        </div>
        <OriginTag kind="prior" />
      </div>
    </motion.button>
  );
}
