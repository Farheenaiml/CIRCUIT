import { useState } from "react";
import { motion } from "framer-motion";
import { Play, ShieldAlert } from "lucide-react";
import type { Citation, RcaAnalysis } from "@/lib/types";
import { useRcaAnalyses, useRunRca } from "@/lib/queries";
import { useUI } from "@/store/ui";
import { cn, fmtDateTime } from "@/lib/utils";
import { stagger } from "@/lib/motion";
import { Button } from "@/components/ui/button";
import { OriginTag } from "@/components/common/OriginTag";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorState } from "@/components/common/ErrorState";
import { Skeleton } from "@/components/common/LoadingSkeleton";
import { RootCauseCard } from "./RootCauseCard";
import { RcaGraph } from "./RcaGraph";
import { RecordDrawer } from "./RecordDrawer";

function Header({ a }: { a: RcaAnalysis }) {
  return (
    <div className="space-y-2" data-testid="rca-header">
      <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-muted">
        <span className="text-fg2" data-testid="rca-analysis-id">{a.id}</span><span>·</span>
        <span>{a.anomaly_source === "computed_detector" ? `detector run ${a.run_id}` : "seeded interval labels"}</span><span>·</span>
        <span>{a.dataset_version_id}</span><span>·</span><span>{fmtDateTime(a.created_at)}</span>
        <OriginTag kind={a.input_origin === "synthetic_seed" ? "synthetic_input" : "computed"} />
        {a.anomaly_source === "seeded_label" && <OriginTag kind="seeded" />}
      </div>
      {a.warnings.map((w) => <p key={w} className="flex items-start gap-1.5 text-[12px] text-amber"><ShieldAlert className="mt-0.5 h-3 w-3 shrink-0" />{w}</p>)}
      <p className="text-[11.5px] text-muted">
        final = (0.20·T + 0.30·S + 0.20·M + 0.30·R) × (1 − 0.6·C). Scores rank how well stored evidence fits each cause. Sensor flags are statistical association, not proof of causation.
      </p>
    </div>
  );
}

function Summary({ a }: { a: RcaAnalysis }) {
  if (!a.summary.length) return null;
  return (
    <section className="rounded-md border border-line-soft bg-surface p-4" data-testid="rca-summary">
      <h3 className="eyebrow mb-2">Why this order</h3>
      <ul className="space-y-1.5 text-[12.5px] leading-relaxed text-fg2">{a.summary.map((s) => <li key={s}>{s}</li>)}</ul>
    </section>
  );
}

function Controls({ caseId, runId, hasRun }: { caseId?: string; runId?: string; hasRun: boolean }) {
  const [src, setSrc] = useState<"run" | "seeded">(hasRun ? "run" : "seeded");
  const m = useRunRca();
  const body = runId ? { run_id: runId } : { case_id: caseId, use_seeded_labels: src === "seeded" };
  return (
    <div className="flex flex-wrap items-center justify-between gap-3" data-testid="rca-controls">
      {runId ? <span className="text-[12px] text-muted">Findings for detector run <span className="num text-fg2">{runId}</span></span> : <div className="flex rounded-md border border-line bg-surface p-1">
        {(["run", "seeded"] as const).map((s) => (
          <button key={s} disabled={s === "run" && !hasRun} onClick={() => setSrc(s)} data-testid={`rca-source-${s}`}
            className={cn("relative rounded-[5px] px-2.5 py-1 text-[12px] transition-colors disabled:opacity-40", src === s ? "text-fg" : "text-muted hover:text-fg2")}>
            {src === s && <motion.span layoutId="rca-source" className="absolute inset-0 rounded-[5px] bg-elevated" />}
            <span className="relative">{s === "run" ? "Latest detector run" : "Seeded labels"}</span>
          </button>
        ))}
      </div>}
      <Button variant="primary" size="sm" disabled={m.isPending} onClick={() => m.mutate(body)} data-testid="rca-run-button">
        <Play />{m.isPending ? "Ranking…" : "Rank root causes"}
      </Button>
      {m.error && <div className="w-full"><ErrorState error={m.error} title="Ranking failed" /></div>}
    </div>
  );
}

export function RcaPanel({ caseId, runId, hasRun }: { caseId?: string; runId?: string; hasRun: boolean }) {
  const { data, isLoading, error, refetch } = useRcaAnalyses(runId ? { run_id: runId } : { case_id: caseId });
  const [view, setView] = useState<"cards" | "graph">("cards");
  const [record, setRecord] = useState<string | null>(null);
  const inspect = useUI((s) => s.inspectEvidence);
  const selected = useUI((s) => s.selectedHypothesisId);
  const select = useUI((s) => s.selectHypothesis);
  const open = (c: Citation) => (c.ref_type === "evidence" ? inspect(c.ref_id) : setRecord(c.ref_id));
  const a = data?.items[0];
  return (
    <div className="space-y-6" data-testid="rca-panel">
      <Controls caseId={caseId} runId={runId} hasRun={hasRun} />
      {isLoading ? <Skeleton className="h-72" /> : error ? <ErrorState error={error} title="Could not load RCA analyses" onRetry={() => refetch()} /> : !a ? (
        <EmptyState title="No ranking yet" description="Rank root causes to score each candidate against stored evidence, anomaly intervals and maintenance records." testId="rca-empty" />
      ) : (
        <motion.div key={a.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="space-y-6">
          <Header a={a} />
          {a.hypotheses.length === 0 ? <EmptyState title="No candidate causes to rank" description="No hypotheses are recorded for this case. CIRCUIT does not invent causes." testId="rca-no-hypotheses" /> : (
            <>
              <Summary a={a} />
              <div className="flex items-center justify-between">
                <h3 className="text-[14px] font-medium text-fg">Ranked root causes</h3>
                <div className="flex gap-1">
                  {(["cards", "graph"] as const).map((v) => (
                    <button key={v} onClick={() => setView(v)} data-testid={`rca-view-${v}`}
                      className={cn("rounded-sm border px-2 py-1 font-mono text-[10.5px] uppercase tracking-[0.06em] transition-colors", view === v ? "border-fg/50 bg-elevated text-fg" : "border-line text-muted hover:text-fg2")}>
                      {v === "cards" ? "Cards" : "Connections"}
                    </button>
                  ))}
                </div>
              </div>
              {view === "cards" ? (
                <motion.div variants={stagger(0.07)} initial="hidden" animate="show" className="space-y-3" data-testid="rca-ranked-list">
                  {a.hypotheses.map((h) => <RootCauseCard key={h.hypothesis_id} h={h} weights={a.weights} open={h.rank === 1} selected={selected === h.hypothesis_id} onSelect={select} onOpen={open} />)}
                </motion.div>
              ) : (
                <div className="space-y-2">
                  <p className="text-[12px] text-muted">Green supports, red contradicts. Dashed = seeded link, solid = computed rule or detector flag. Click a record to open it.</p>
                  <RcaGraph hypotheses={a.hypotheses} onOpen={open} />
                </div>
              )}
            </>
          )}
        </motion.div>
      )}
      <RecordDrawer id={record} onClose={() => setRecord(null)} />
    </div>
  );
}
