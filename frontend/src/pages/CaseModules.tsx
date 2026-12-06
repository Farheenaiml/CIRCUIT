import type { ReactNode } from "react";
import { Link, NavLink, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft } from "lucide-react";
import { useCaseDetail } from "@/lib/queries";
import { cn } from "@/lib/utils";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag } from "@/components/common/OriginTag";
import { LoadingSkeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { CounterfactualLab } from "@/components/counterfactual/CounterfactualLab";
import { IncidentReplay } from "@/components/replay/IncidentReplay";
import { EvidenceLedger } from "@/components/ledger/EvidenceLedger";

const SUB = [
  { to: "", label: "Workspace" },
  { to: "/counterfactual", label: "Counterfactual" },
  { to: "/replay", label: "Replay" },
  { to: "/ledger", label: "Ledger" },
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
              <span className="relative">{s.label}</span>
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
        <div className="space-y-4">
          <p className="max-w-3xl text-[13px] leading-relaxed text-fg2">
            Disable or restore evidence and adjust scoring weights. Every change re-runs the real Phase 3 scoring engine, including contradiction penalties. Nothing here edits stored evidence or the saved ranking.
          </p>
          <CounterfactualLab d={d} />
        </div>
      )}
    </CaseModuleLayout>
  );
}

export function ReplayPage() {
  return (
    <CaseModuleLayout>
      {(d) => (
        <div className="space-y-4">
          <p className="max-w-3xl text-[13px] leading-relaxed text-fg2">
            A time-synchronised playback of the incident. Scrub the playhead to see sensor traces, anomaly intervals, recorded events and the evidence that existed at that moment. Later findings stay hidden until their own time.
          </p>
          <IncidentReplay caseId={d.case.id} />
        </div>
      )}
    </CaseModuleLayout>
  );
}

export function LedgerPage() {
  return (
    <CaseModuleLayout>
      {(d) => (
        <div className="space-y-4">
          <p className="max-w-3xl text-[13px] leading-relaxed text-fg2">
            An append-only, application-level hash chain over this case's evidence. Each record seals a canonical SHA-256 of the evidence plus the previous record's hash; verification recomputes both to detect modified evidence or a broken chain.
          </p>
          <EvidenceLedger caseId={d.case.id} />
        </div>
      )}
    </CaseModuleLayout>
  );
}
