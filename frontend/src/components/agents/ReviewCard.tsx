import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Bot, ShieldQuestion, Sparkles, Cpu } from "lucide-react";
import type { AgentReview, ReviewStatement } from "@/lib/types";
import { useCreateReview, useReviews } from "@/lib/queries";
import { cn, fmtDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/common/ErrorState";
import { Skeleton } from "@/components/common/LoadingSkeleton";

const TYPE = {
  verified: { label: "VERIFIED", cls: "border-ok/40 text-ok" },
  interpretation: { label: "INTERPRETATION", cls: "border-info/40 text-info" },
  uncertainty: { label: "UNCERTAINTY", cls: "border-amber/40 text-amber" },
};

function Statement({ s, i, role, onOpen }: { s: ReviewStatement; i: number; role: string; onOpen: (id: string) => void }) {
  return (
    <motion.li initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 * i, duration: 0.3 }}
      className="border-b border-line-soft py-3 last:border-0" data-testid={`review-${role}-statement-${i}`}>
      <div className="mb-1.5 flex flex-wrap items-center gap-2">
        <span className={cn("rounded-sm border px-1.5 py-[1px] font-mono text-[9px] tracking-[0.1em]", TYPE[s.type].cls)}>{TYPE[s.type].label}</span>
        {s.category && <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-muted">{s.category.replace("_", " ")}</span>}
      </div>
      <p className="text-[13px] leading-relaxed text-fg">{s.text}</p>
      {(s.citations.length > 0 || s.hypothesis_refs.length > 0) && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {s.citations.map((c) => (
            <button key={c} type="button" onClick={() => onOpen(c)} data-testid={`review-${role}-cite-${i}-${c}`}
              className="num rounded-sm border border-line px-1.5 py-[2px] text-[11px] text-fg2 transition-colors hover:border-fg/50 hover:text-fg">{c}</button>
          ))}
          {s.hypothesis_refs.map((h) => <span key={h} className="num rounded-sm px-1.5 py-[2px] text-[11px] text-muted">{h}</span>)}
        </div>
      )}
    </motion.li>
  );
}

function Meta({ r }: { r: AgentReview }) {
  const v = r.validation;
  return (
    <div className="space-y-1 font-mono text-[10.5px] text-muted" data-testid={`review-${r.role}-meta`}>
      <div className="flex flex-wrap items-center gap-2">
        {r.generator === "llm"
          ? <span className="flex items-center gap-1 text-fg2"><Sparkles className="h-3 w-3" />LLM · {r.model}</span>
          : <span className="flex items-center gap-1 rounded-sm border border-amber/40 px-1.5 text-amber" data-testid={`review-${r.role}-fallback`}><Cpu className="h-3 w-3" />DETERMINISTIC FALLBACK</span>}
        <span>{fmtDateTime(r.created_at)}</span><span>· {r.id}</span>
      </div>
      {r.fallback_reason && <p>reason: {r.fallback_reason}</p>}
      {v.downgraded && v.downgraded.length > 0 && (
        <p className="text-amber" data-testid={`review-${r.role}-downgraded`}>{v.downgraded.length} claim(s) downgraded from verified (unsupported or failed fingerprint recheck)</p>
      )}
      <p data-testid={`review-${r.role}-validation`}>
        citations {v.citations_valid}/{v.citations_checked} valid · {v.statements_kept}/{v.statements_received} statements kept
        {v.rejected_citations.length > 0 && <> · rejected {v.rejected_citations.join(", ")}</>}
      </p>
      <p>Opinion only. Does not change RCA scores.</p>
    </div>
  );
}

export function ReviewCard({ analysisId, role, onOpen }: { analysisId: string; role: "investigator" | "skeptic"; onOpen: (id: string) => void }) {
  const { data, isLoading, error, refetch } = useReviews(analysisId, role);
  const m = useCreateReview();
  const [showDropped, setShowDropped] = useState(false);
  const r = data?.items[0];
  const Icon = role === "investigator" ? Bot : ShieldQuestion;
  return (
    <section className="panel flex min-w-0 flex-col p-5" data-testid={`review-card-${role}`}>
      <header className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-[14px] font-medium text-fg"><Icon className="h-4 w-4 text-fg2" />{role === "investigator" ? "Investigator" : "Skeptic"}</h3>
        <div className="flex gap-1.5">
          <Button size="sm" variant="ghost" disabled={m.isPending} onClick={() => m.mutate({ analysis_id: analysisId, role, mode: "deterministic" })} data-testid={`review-${role}-deterministic`}>Rule-based</Button>
          <Button size="sm" variant="primary" disabled={m.isPending} onClick={() => m.mutate({ analysis_id: analysisId, role, mode: "llm" })} data-testid={`review-${role}-generate`}>
            {m.isPending ? "Thinking…" : r ? "Regenerate" : "Generate"}
          </Button>
        </div>
      </header>
      <p className="mb-3 text-[12px] text-muted">{role === "investigator" ? "Explains the computed ranking. Every claim cites stored records." : "Challenges the leading cause with contradictions, alternatives and missing information."}</p>
      {m.isPending && <Skeleton className="mb-3 h-24" />}
      {m.error && <ErrorState error={m.error} title="Review failed" />}
      {isLoading ? <Skeleton className="h-40" /> : error ? <ErrorState error={error} title="Could not load reviews" onRetry={() => refetch()} /> : !r ? (
        <p className="py-6 text-center text-[12.5px] text-muted" data-testid={`review-${role}-empty`}>No review yet.</p>
      ) : (
        <AnimatePresence mode="wait">
          <motion.div key={r.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-3">
            <p className="text-[14px] font-medium leading-snug text-fg" data-testid={`review-${role}-headline`}>{r.headline}</p>
            <ul>{r.statements.map((s, i) => <Statement key={i} s={s} i={i} role={role} onOpen={onOpen} />)}</ul>
            {r.validation.dropped.length > 0 && (
              <button type="button" onClick={() => setShowDropped(!showDropped)} className="text-[11.5px] text-muted underline-offset-4 hover:underline" data-testid={`review-${role}-dropped-toggle`}>
                {r.validation.dropped.length} statement(s) removed by validation
              </button>
            )}
            {showDropped && <ul className="space-y-1 text-[11.5px] text-muted">{r.validation.dropped.map((d) => <li key={d}>— {d}</li>)}</ul>}
            <Meta r={r} />
          </motion.div>
        </AnimatePresence>
      )}
    </section>
  );
}
