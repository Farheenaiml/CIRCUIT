import type { ReactNode } from "react";
import { Link, NavLink, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft } from "lucide-react";
import { useCaseDetail } from "@/lib/queries";
import { cn, fmtDateTime } from "@/lib/utils";
import { PhasePlaceholder } from "@/components/common/PhasePlaceholder";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag } from "@/components/common/OriginTag";
import { InvestigationTimeline } from "@/components/common/InvestigationTimeline";
import { LoadingSkeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";

const SUB = [
  { to: "", label: "Workspace", phase: null },
  { to: "/counterfactual", label: "Counterfactual", phase: 6 },
  { to: "/replay", label: "Replay", phase: 7 },
  { to: "/ledger", label: "Ledger", phase: 7 },
];

export function CaseSubNav({ caseId, className }: { caseId: string; className?: string }) {
  return (
    <nav aria-label="Case views" className={cn("flex flex-wrap items-center gap-1 rounded-md border border-line bg-surface p-1 w-fit", className)}>
      {SUB.map((s) => (
        <NavLink key={s.label} end to={`/investigations/${caseId}${s.to}`} data-testid={`case-subnav-${s.label.toLowerCase()}`}
          className={({ isActive }) => cn("relative rounded-[5px] px-3 py-1.5 text-[12.5px] transition-colors", isActive ? "text-fg" : "text-muted hover:text-fg2")}>
          {({ isActive }) => (
            <>
              {isActive && <motion.span layoutId={`case-subnav-${caseId}`} className="absolute inset-0 rounded-[5px] bg-elevated" />}
              <span className="relative flex items-center gap-1.5">{s.label}{s.phase && <span className="font-mono text-[9.5px] text-muted">P{s.phase}</span>}</span>
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );
}

function CaseModuleLayout({ children }: { children: (d: NonNullable<ReturnType<typeof useCaseDetail>["data"]>) => ReactNode }) {
  const { id = "" } = useParams();
  const { data, isLoading, error, refetch } = useCaseDetail(id);
  if (isLoading) return <LoadingSkeleton />;
  if (error || !data) return <ErrorState error={error} title="Investigation unavailable" onRetry={() => refetch()} />;
  return (
    <div className="space-y-6">
      <Link to={`/investigations/${data.case.id}`} className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-fg"><ArrowLeft className="h-3.5 w-3.5" /> Back to workspace</Link>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2"><span className="num text-[12px] text-fg2">{data.case.id}</span><StatusBadge status={data.case.status} /><OriginTag kind="synthetic" /></div>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-fg" data-testid="page-title">{data.case.title}</h1>
        </div>
        <CaseSubNav caseId={data.case.id} />
      </div>
      {children(data)}
    </div>
  );
}

export function CounterfactualPage() {
  return (
    <CaseModuleLayout>
      {(d) => (
        <PhasePlaceholder phase={6} title="Counterfactual analysis" modules={["counterfactual", "stability"]}
          description="Ask whether the trip would still have occurred if a candidate cause were removed or a maintenance action had gone differently. Scenarios will be simulated against the case data; nothing is simulated in Phase 1."
          capabilities={["Define interventions per hypothesis (e.g. 'oil grade = VG 46')", "Re-run scoring on perturbed evidence and report the delta", "Stability runs that test whether the ranking survives window and evidence perturbations"]}
          contracts={["CounterfactualScenario", "StabilityRun"]}>
          <div className="panel p-6">
            <h3 className="eyebrow mb-3">Hypotheses that will receive scenarios</h3>
            <ul className="space-y-2">{d.hypotheses.map((h) => <li key={h.id} className="flex items-center gap-3 text-[13px] text-fg"><span className="num text-[11px] text-muted">{h.id}</span>{h.title}</li>)}</ul>
            {!d.hypotheses.length && <p className="text-[13px] text-muted">No hypotheses on this case.</p>}
          </div>
        </PhasePlaceholder>
      )}
    </CaseModuleLayout>
  );
}

export function ReplayPage() {
  return (
    <CaseModuleLayout>
      {(d) => (
        <PhasePlaceholder phase={7} title="Incident replay" modules={["replay"]}
          description="A time-synchronised playback of the incident: sensor traces, alarms, work orders and every reasoning step, scrubbed together like a flight-data recorder. Phase 1 shows the recorded events that will feed the replay."
          capabilities={["Scrubbable playhead synced across all channels", "Reasoning steps appear at the moment their evidence becomes available", "Export a replay bundle for review boards"]}
          contracts={["InvestigationCase.timeline", "AnomalyInterval", "EvidenceItem"]}>
          <div className="panel p-6">
            <h3 className="eyebrow mb-3">Recorded events available for replay</h3>
            <InvestigationTimeline variant="log" events={d.case.timeline} />
          </div>
        </PhasePlaceholder>
      )}
    </CaseModuleLayout>
  );
}

export function LedgerPage() {
  return (
    <CaseModuleLayout>
      {(d) => (
        <PhasePlaceholder phase={7} title="Evidence ledger" modules={["ledger"]}
          description="An append-only, hash-chained record of every evidence addition, score change and reviewer action. The ledger chain is not built yet; below are the per-item content hashes (computed at seed time) that it will seal."
          capabilities={["Sequential LedgerRecord entries with previous-hash linkage", "Tamper detection by recomputing the chain", "Signed export for auditors"]}
          contracts={["LedgerRecord"]}>
          <div className="panel overflow-hidden" data-testid="ledger-hash-table">
            <div className="flex items-center justify-between border-b border-line px-5 py-3"><h3 className="eyebrow">Evidence content hashes</h3><OriginTag kind="computed" /></div>
            <ul className="divide-y divide-line-soft">
              {d.evidence.map((e) => (
                <li key={e.evidence_id} className="grid gap-1 px-5 py-2.5 md:grid-cols-[120px_1fr_2fr] md:items-center md:gap-4">
                  <span className="num text-[11.5px] text-fg2">{e.evidence_id}</span>
                  <span className="truncate text-[12.5px] text-fg">{e.title}</span>
                  <span className="num truncate text-[11px] text-muted">{e.content_hash}</span>
                </li>
              ))}
            </ul>
            {!d.evidence.length && <p className="p-5 text-[13px] text-muted">No evidence on this case.</p>}
            <p className="border-t border-line px-5 py-3 font-mono text-[10.5px] text-muted">recorded {fmtDateTime(d.evidence[0]?.recorded_at)}</p>
          </div>
        </PhasePlaceholder>
      )}
    </CaseModuleLayout>
  );
}
