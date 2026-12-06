import { useState } from "react";
import type { PoolItem } from "@/lib/types";
import { cn, fmtDateTime } from "@/lib/utils";
import { Switch } from "@/components/ui/switch";

const GROUPS: [string, string][] = [["evidence", "Evidence items"], ["maintenance_event", "Maintenance records"], ["anomaly_interval", "Anomaly intervals"]];

function Row({ p, off, linked, onToggle }: { p: PoolItem; off: boolean; linked: boolean; onToggle: () => void }) {
  return (
    <li className={cn("flex items-start gap-3 py-2.5 transition-opacity", (off || linked) && "opacity-50")} data-testid={`cf-pool-item-${p.ref_id}`}>
      <Switch checked={!off && !linked} disabled={linked} onCheckedChange={onToggle} aria-label={`Use ${p.ref_id}`} data-testid={`cf-toggle-${p.ref_id}`} className="mt-0.5" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className={cn("num text-[11.5px] text-fg2", (off || linked) && "line-through")}>{p.ref_id}</span>
          {linked && <span className="rounded-sm border border-amber/40 px-1 font-mono text-[9px] text-amber" data-testid={`cf-linked-${p.ref_id}`}>LINKED OFF</span>}
          {p.cited_by.length > 0 && <span className="font-mono text-[9.5px] text-muted">cited by {p.cited_by.length}</span>}
        </div>
        <p className="truncate text-[12px] text-fg" title={p.label}>{p.label}</p>
        <p className="font-mono text-[10px] text-muted">{p.observed_at ? fmtDateTime(p.observed_at) : "undated"}</p>
      </div>
    </li>
  );
}

export function EvidencePool({ pool, disabled, linked, onToggle, onRestoreAll }: {
  pool: PoolItem[]; disabled: Set<string>; linked?: Set<string>; onToggle: (id: string) => void; onRestoreAll: () => void;
}) {
  const [citedOnly, setCitedOnly] = useState(true);
  const linkedSet = linked ?? new Set<string>();
  const items = citedOnly ? pool.filter((p) => p.cited_by.length || disabled.has(p.ref_id) || linkedSet.has(p.ref_id)) : pool;
  return (
    <section className="panel p-5" data-testid="cf-pool">
      <div className="mb-2 flex items-center justify-between gap-2">
        <h3 className="eyebrow">Evidence in scope <span className="num text-muted">({disabled.size} off{linkedSet.size ? ` · ${linkedSet.size} linked` : ""})</span></h3>
        <div className="flex gap-2 text-[11.5px]">
          <button type="button" onClick={() => setCitedOnly(!citedOnly)} className="text-muted hover:text-fg2" data-testid="cf-pool-filter">{citedOnly ? "Show all" : "Cited only"}</button>
          <button type="button" disabled={!disabled.size} onClick={onRestoreAll} className="text-muted hover:text-fg2 disabled:opacity-40" data-testid="cf-restore-all">Restore all</button>
        </div>
      </div>
      {linkedSet.size > 0 && (
        <p className="mb-1 rounded-sm border border-amber/30 bg-amber/5 px-2 py-1 text-[10.5px] leading-snug text-amber" data-testid="cf-linked-note">
          {linkedSet.size} record(s) auto-disabled because they share a source with a record you turned off.
        </p>
      )}
      <div className="max-h-[560px] overflow-y-auto pr-1">
        {GROUPS.map(([t, label]) => {
          const g = items.filter((p) => p.ref_type === t);
          if (!g.length) return null;
          return (
            <div key={t} className="mt-3">
              <h4 className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">{label}</h4>
              <ul className="divide-y divide-line-soft">{g.map((p) => <Row key={p.ref_id} p={p} off={disabled.has(p.ref_id)} linked={linkedSet.has(p.ref_id)} onToggle={() => onToggle(p.ref_id)} />)}</ul>
            </div>
          );
        })}
      </div>
    </section>
  );
}
