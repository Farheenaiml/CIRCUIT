import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Play } from "lucide-react";
import type { CaseDetail, CfScenario } from "@/lib/types";
import { useEvaluateCf, useRcaAnalyses, useRunRca } from "@/lib/queries";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorState } from "@/components/common/ErrorState";
import { Skeleton } from "@/components/common/LoadingSkeleton";
import { OriginTag } from "@/components/common/OriginTag";
import { DEFAULT_PENALTY, DEFAULT_WEIGHTS, WeightControls, type Weights } from "./WeightControls";
import { EvidencePool } from "./EvidencePool";
import { RankingCompare } from "./RankingCompare";
import { ScenarioPanel } from "./ScenarioPanel";
import { StabilityPanel } from "./StabilityPanel";

function Lab({ caseId, analysisId: initial }: { caseId: string; analysisId: string }) {
  const [analysisId, setAnalysisId] = useState(initial);
  const [disabled, setDisabled] = useState<Set<string>>(new Set());
  const [weights, setWeights] = useState<Weights>(DEFAULT_WEIGHTS);
  const [penalty, setPenalty] = useState(DEFAULT_PENALTY);
  const [active, setActive] = useState<string | null>(null);
  const ev = useEvaluateCf();
  const req = useMemo(() => ({ analysis_id: analysisId, disabled_refs: [...disabled].sort(), weights, penalty_weight: penalty }), [analysisId, disabled, weights, penalty]);
  const key = JSON.stringify(req);
  useEffect(() => {
    const t = setTimeout(() => ev.mutate(req), 250);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const toggle = (id: string) => { setActive(null); setDisabled((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; }); };
  const load = (s: CfScenario) => {
    setAnalysisId(s.analysis_id); setDisabled(new Set(s.disabled_refs));
    setWeights({ ...DEFAULT_WEIGHTS, ...s.weights } as Weights); setPenalty(s.penalty_weight); setActive(s.id);
  };
  const r = ev.data;
  return (
    <div className="grid gap-6 xl:grid-cols-[360px_1fr]" data-testid="cf-lab">
      <div className="space-y-6">
        <WeightControls weights={weights} penalty={penalty} normalized={r?.weights} onWeights={(w) => { setActive(null); setWeights(w); }} onPenalty={(p) => { setActive(null); setPenalty(p); }} />
        {r ? <EvidencePool pool={r.pool} disabled={disabled} linked={new Set(r.linked_refs)} onToggle={toggle} onRestoreAll={() => { setActive(null); setDisabled(new Set()); }} /> : <Skeleton className="h-64" />}
      </div>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-muted">
          <span>Recomputed live with the Phase 3 scoring engine on {analysisId}</span><OriginTag kind="synthetic_input" />
          {ev.isPending && <span className="text-fg2" data-testid="cf-recomputing">recomputing…</span>}
        </div>
        {ev.error && <ErrorState error={ev.error} title="Recompute failed" onRetry={() => ev.mutate(req)} />}
        {r ? <RankingCompare r={r} pending={ev.isPending} /> : !ev.error && <Skeleton className="h-72" />}
        <StabilityPanel analysisId={analysisId} />
        <ScenarioPanel caseId={caseId} current={req} activeId={active} onLoad={load} />
      </div>
    </div>
  );
}

export function CounterfactualLab({ d }: { d: CaseDetail }) {
  const { data, isLoading, error, refetch } = useRcaAnalyses({ case_id: d.case.id });
  const run = useRunRca();
  if (isLoading) return <Skeleton className="h-80" />;
  if (error) return <ErrorState error={error} title="Could not load RCA analyses" onRetry={() => refetch()} />;
  const a = data?.items[0];
  if (!d.hypotheses.length) return <EmptyState title="No candidate causes on this case" description="Counterfactuals need ranked hypotheses. CIRCUIT does not invent causes." testId="cf-no-hypotheses" />;
  if (!a) return (
    <EmptyState title="No computed ranking yet" description="Rank root causes first; the lab replays that ranking with your changes." testId="cf-needs-rca"
      action={<div className="flex gap-2"><Button size="sm" variant="primary" disabled={run.isPending} onClick={() => run.mutate({ case_id: d.case.id })} data-testid="cf-run-rca"><Play />{run.isPending ? "Ranking…" : "Rank now"}</Button>
        <Link to={`/investigations/${d.case.id}`} className="text-[12.5px] text-fg2 hover:underline">Open workspace</Link></div>} />
  );
  return <Lab key={a.id} caseId={d.case.id} analysisId={a.id} />;
}
