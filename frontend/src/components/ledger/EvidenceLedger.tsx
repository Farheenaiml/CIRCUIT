import { useState } from "react";
import { ShieldCheck, ShieldAlert, ShieldQuestion, RefreshCw, ChevronRight } from "lucide-react";
import type { LedgerEntry, LedgerResponse, VerifyState } from "@/lib/types";
import { useLedger, useSealLedger } from "@/lib/queries";
import { cn, fmtDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { OriginTag } from "@/components/common/OriginTag";
import { Skeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";

const STATE: Record<VerifyState, { cls: string; Icon: typeof ShieldCheck }> = {
  VERIFIED: { cls: "text-ok border-ok/40", Icon: ShieldCheck },
  MISMATCH: { cls: "text-crit border-crit/40", Icon: ShieldAlert },
  UNVERIFIABLE: { cls: "text-amber border-amber/40", Icon: ShieldQuestion },
};

function StateBadge({ state, className }: { state: VerifyState; className?: string }) {
  const { cls, Icon } = STATE[state];
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-sm border px-2 py-0.5 font-mono text-[10.5px] tracking-[0.1em]", cls, className)}>
      <Icon className="h-3.5 w-3.5" />{state}
    </span>
  );
}

function Row({ e }: { e: LedgerEntry }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="border-b border-line-soft last:border-0" data-testid={`ledger-entry-${e.evidence_id}`}>
      <button type="button" onClick={() => setOpen(!open)} className="grid w-full grid-cols-[28px_1fr_auto] items-center gap-3 px-4 py-3 text-left hover:bg-surface/60">
        <ChevronRight className={cn("h-3.5 w-3.5 text-muted transition-transform", open && "rotate-90")} />
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="num text-[11.5px] text-fg2">#{e.sequence}</span>
            <span className="num text-[12px] text-fg">{e.evidence_id}</span>
            <span className="font-mono text-[9.5px] uppercase tracking-[0.08em] text-muted">{e.kind.replace(/_/g, " ")}</span>
            {e.synthetic && <OriginTag kind="synthetic" />}
          </div>
          <p className="mt-0.5 truncate text-[12.5px] text-fg2" title={e.title}>{e.title}</p>
          <p className="num mt-0.5 truncate text-[10px] text-muted">{e.source_type} · {e.source_id} · {fmtDateTime(e.timestamp)}{e.dataset_version_id ? ` · ${e.dataset_version_id}` : ""}</p>
        </div>
        <StateBadge state={e.state} />
      </button>
      {open && (
        <div className="space-y-2 border-t border-line-soft bg-surface/40 px-4 py-3 font-mono text-[10.5px] text-muted" data-testid={`ledger-detail-${e.evidence_id}`}>
          <p className="text-[11.5px] text-fg2">{e.detail}</p>
          <Field label="provenance" value={e.provenance_source} />
          <Field label="stored fingerprint" value={e.stored_fingerprint} />
          <Field label="sealed payload hash" value={e.sealed_payload_hash} />
          <Field label="recomputed payload hash" value={e.recomputed_payload_hash} tone={e.recomputed_payload_hash && e.recomputed_payload_hash !== e.sealed_payload_hash ? "crit" : undefined} />
          <Field label="previous record hash" value={e.previous_hash ?? "∅ (genesis)"} />
          <Field label="record hash" value={e.record_hash} />
          <p>chain linkage: <span className={e.chain_linked ? "text-ok" : "text-crit"}>{e.chain_linked ? "intact" : "BROKEN"}</span></p>
        </div>
      )}
    </li>
  );
}

function Field({ label, value, tone }: { label: string; value: string | null; tone?: "crit" }) {
  return (
    <p className="grid grid-cols-[150px_1fr] gap-2">
      <span className="text-muted">{label}</span>
      <span className={cn("break-all", tone === "crit" ? "text-crit" : "text-fg2")}>{value || "—"}</span>
    </p>
  );
}

function Summary({ d, onVerify, verifying, onSeal, sealing }: {
  d: LedgerResponse; onVerify: () => void; verifying: boolean; onSeal: () => void; sealing: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-surface p-4" data-testid="ledger-summary">
      <div className="flex flex-wrap items-center gap-4">
        <StateBadge state={d.chain_state} className="px-2.5 py-1 text-[12px]" />
        <div className="flex gap-4 font-mono text-[11px] text-muted">
          <span className="text-ok">{d.verified} verified</span>
          <span className={d.mismatched ? "text-crit" : ""}>{d.mismatched} mismatch</span>
          <span className={d.unverifiable ? "text-amber" : ""}>{d.unverifiable} unverifiable</span>
          <span>{d.entry_count} sealed records</span>
          {!!d.unsealed_evidence_ids.length && <span className="text-amber">{d.unsealed_evidence_ids.length} unsealed</span>}
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {!!d.unsealed_evidence_ids.length && (
          <Button size="sm" variant="primary" onClick={onSeal} disabled={sealing} data-testid="ledger-seal">
            {sealing ? "Sealing…" : `Seal ${d.unsealed_evidence_ids.length} new record(s)`}
          </Button>
        )}
        <Button size="sm" variant="secondary" onClick={onVerify} disabled={verifying} data-testid="ledger-verify">
          <RefreshCw className={cn(verifying && "animate-spin")} />Re-verify chain
        </Button>
      </div>
    </div>
  );
}

export function EvidenceLedger({ caseId }: { caseId: string }) {
  const { data, isLoading, error, refetch, isFetching } = useLedger(caseId);
  const seal = useSealLedger(caseId);
  if (isLoading) return <Skeleton className="h-96" />;
  if (error || !data) return <ErrorState error={error} title="Ledger unavailable" onRetry={() => refetch()} />;
  return (
    <div className="space-y-4" data-testid="evidence-ledger">
      <Summary d={data} onVerify={() => refetch()} verifying={isFetching}
        onSeal={() => seal.mutate()} sealing={seal.isPending} />
      {seal.error && <ErrorState error={seal.error} title="Could not seal evidence" />}
      <section className="panel overflow-hidden">
        <div className="flex items-center justify-between border-b border-line px-4 py-3">
          <h3 className="eyebrow">Append-only evidence chain</h3>
          <span className="font-mono text-[10px] text-muted">sealed {fmtDateTime(data.sealed_at)}</span>
        </div>
        {data.entries.length ? <ul>{data.entries.map((e) => <Row key={e.evidence_id} e={e} />)}</ul>
          : <p className="p-5 text-[13px] text-muted">No evidence sealed for this case.</p>}
      </section>
      <aside className="rounded-md border border-line bg-surface p-4" data-testid="ledger-limitations">
        <h4 className="eyebrow mb-2">What this does and does not prove</h4>
        <p className="mb-2 text-[12.5px] leading-relaxed text-fg2">{data.note}</p>
        <ul className="space-y-1 text-[12px] leading-relaxed text-muted">
          {data.limitations.map((l) => <li key={l} className="flex gap-2"><span className="text-muted">—</span>{l}</li>)}
        </ul>
      </aside>
    </div>
  );
}
