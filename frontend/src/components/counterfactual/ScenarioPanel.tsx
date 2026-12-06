import { useState } from "react";
import { Archive, Save, Upload } from "lucide-react";
import type { CfRequest, CfScenario } from "@/lib/types";
import { useArchiveScenario, useSaveScenario, useScenarios } from "@/lib/queries";
import { fmtDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/common/ErrorState";
import { Skeleton } from "@/components/common/LoadingSkeleton";

export function ScenarioPanel({ caseId, current, activeId, onLoad }: {
  caseId: string; current: CfRequest; activeId: string | null; onLoad: (s: CfScenario) => void;
}) {
  const [name, setName] = useState("");
  const { data, isLoading, error, refetch } = useScenarios(caseId);
  const save = useSaveScenario();
  const archive = useArchiveScenario();
  return (
    <section className="panel space-y-4 p-5" data-testid="cf-scenarios">
      <h3 className="eyebrow">Scenarios</h3>
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (name.trim()) save.mutate({ ...current, name }, { onSuccess: (s) => { setName(""); onLoad(s); } }); }}>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Scenario name" maxLength={80} data-testid="cf-scenario-name"
          className="h-8 min-w-0 flex-1 rounded-md border border-line bg-surface px-2.5 text-[12.5px] text-fg placeholder:text-muted focus:border-fg/50 focus:outline-none" />
        <Button size="sm" variant="primary" type="submit" disabled={!name.trim() || save.isPending} data-testid="cf-scenario-save"><Save />{save.isPending ? "Saving…" : "Save"}</Button>
      </form>
      {save.error && <ErrorState error={save.error} title="Could not save scenario" />}
      {isLoading ? <Skeleton className="h-20" /> : error ? <ErrorState error={error} title="Could not load scenarios" onRetry={() => refetch()} /> : !data?.items.length ? (
        <p className="text-[12px] text-muted" data-testid="cf-scenarios-empty">No saved scenarios yet.</p>
      ) : (
        <ul className="divide-y divide-line-soft">
          {data.items.map((s) => (
            <li key={s.id} className="flex items-center gap-3 py-2.5" data-testid={`cf-scenario-${s.id}`}>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[12.5px] text-fg">{s.name}{activeId === s.id && <span className="ml-2 font-mono text-[9.5px] text-ok">LOADED</span>}</p>
                <p className="font-mono text-[10px] text-muted">{s.disabled_refs.length} off · leader {s.result.modified[0]?.hypothesis_id ?? "—"} · {fmtDateTime(s.created_at)}</p>
              </div>
              <Button size="sm" variant="ghost" onClick={() => onLoad(s)} data-testid={`cf-scenario-load-${s.id}`}><Upload />Load</Button>
              <Button size="sm" variant="ghost" onClick={() => archive.mutate(s.id)} aria-label="Archive scenario" data-testid={`cf-scenario-archive-${s.id}`}><Archive /></Button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
