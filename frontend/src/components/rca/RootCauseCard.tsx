import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, ChevronDown, Minus, X } from "lucide-react";
import type { Citation, RankedHypothesis } from "@/lib/types";
import { cn } from "@/lib/utils";
import { fadeUp } from "@/lib/motion";
import { OriginTag } from "@/components/common/OriginTag";
import { ScoreBreakdown } from "./ScoreBreakdown";
import { CitationGroup } from "./CitationChip";

const CONF = {
  high: "border-ok/40 text-ok", moderate: "border-info/40 text-info", limited: "border-amber/40 text-amber", insufficient: "border-line text-muted",
};

function RuleChecks({ h }: { h: RankedHypothesis }) {
  return (
    <ul className="space-y-1">
      {h.rule_checks.map((r) => (
        <li key={r.name} className="flex items-start gap-2 text-[11.5px]">
          {r.passed === true ? <Check className="mt-0.5 h-3 w-3 shrink-0 text-ok" /> : r.passed === false ? <X className="mt-0.5 h-3 w-3 shrink-0 text-crit" /> : <Minus className="mt-0.5 h-3 w-3 shrink-0 text-muted" />}
          <span className="num text-fg2">{r.name}</span><span className="text-muted">— {r.detail}</span>
        </li>
      ))}
    </ul>
  );
}

export function RootCauseCard({ h, weights, open: initial, selected, onSelect, onOpen }: {
  h: RankedHypothesis; weights: Record<string, number>; open: boolean; selected: boolean;
  onSelect: (id: string | null) => void; onOpen: (c: Citation) => void;
}) {
  const [open, setOpen] = useState(initial);
  const by = (p: Citation["polarity"]) => h.citations.filter((c) => c.polarity === p);
  return (
    <motion.article variants={fadeUp} layout data-testid={`root-cause-card-${h.hypothesis_id}`}
      className={cn("relative rounded-lg border bg-card transition-colors duration-200", selected ? "border-fg/60" : "border-line")}>
      <button type="button" onClick={() => setOpen(!open)} className="flex w-full items-start gap-4 p-4 text-left" data-testid={`root-cause-toggle-${h.hypothesis_id}`}>
        <span className="num mt-0.5 text-[22px] font-semibold leading-none text-muted">#{h.rank}</span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-[14.5px] font-medium leading-snug text-fg">{h.title}</h4>
            <span className={cn("rounded-sm border px-1.5 py-[1px] font-mono text-[9.5px] uppercase tracking-[0.1em]", CONF[h.confidence])} data-testid={`root-cause-confidence-${h.hypothesis_id}`}>{h.confidence} confidence</span>
          </div>
          <p className="mt-0.5 text-[12px] text-muted">{h.component} · <span className="num">{h.hypothesis_id}</span>{h.prior_score != null && <> · seeded prior <span className="num">{Math.round(h.prior_score * 100)}%</span></>}</p>
          <div className="mt-2 flex items-center gap-3 font-mono text-[11px]">
            <span className="flex items-center gap-1 text-ok"><Check className="h-3 w-3" />{h.supporting_evidence_ids.length}</span>
            <span className="flex items-center gap-1 text-crit"><X className="h-3 w-3" />{h.contradicting_evidence_ids.length}</span>
            <OriginTag kind="computed" />
          </div>
        </div>
        <div className="text-right">
          <div className="num text-[24px] font-semibold leading-none text-fg" data-testid={`root-cause-score-${h.hypothesis_id}`}>{h.score.toFixed(2)}</div>
          <ChevronDown className={cn("ml-auto mt-2 h-4 w-4 text-muted transition-transform duration-200", open && "rotate-180")} />
        </div>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.28 }} className="overflow-hidden">
            <div className="space-y-5 border-t border-line-soft p-4 pt-4">
              <ScoreBreakdown b={h.breakdown} weights={weights} testId={`score-breakdown-${h.hypothesis_id}`} />
              <ul className="space-y-1 text-[12px] leading-relaxed text-fg2">{h.why.map((w) => <li key={w}>— {w}</li>)}</ul>
              <CitationGroup title="Supporting" items={by("supports")} hypId={h.hypothesis_id} onOpen={onOpen} />
              <CitationGroup title="Contradicting" items={by("contradicts")} hypId={h.hypothesis_id} onOpen={onOpen} />
              <CitationGroup title="Retrieved context (not scored as support)" items={by("related")} hypId={h.hypothesis_id} onOpen={onOpen} />
              <div><h5 className="eyebrow mb-1.5">Rule checks</h5><RuleChecks h={h} /></div>
              <button type="button" onClick={() => onSelect(selected ? null : h.hypothesis_id)} data-testid={`root-cause-focus-${h.hypothesis_id}`}
                className="text-[12px] text-fg2 underline-offset-4 hover:text-fg hover:underline">
                {selected ? "Clear evidence focus" : "Focus evidence panel on this cause"}
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.article>
  );
}
