import { useState } from "react";
import { motion } from "framer-motion";
import { Activity, ChevronDown } from "lucide-react";
import type { StabilityResult } from "@/lib/types";
import { useStability } from "@/lib/queries";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/common/ErrorState";
import { Skeleton } from "@/components/common/LoadingSkeleton";

function FreqBar({ label, value, tone }: { label: string; value: number; tone: string }) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between font-mono text-[10.5px] text-muted"><span>{label}</span><span className="text-fg2">{(value * 100).toFixed(1)}%</span></div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-elevated">
        <motion.div className={cn("h-full rounded-full", tone)} initial={false} animate={{ width: `${value * 100}%` }} transition={{ duration: 0.45 }} />
      </div>
    </div>
  );
}

function Results({ r }: { r: StabilityResult }) {
  const [showSettings, setShowSettings] = useState(false);
  return (
    <div className="space-y-4" data-testid="stability-results">
      <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[11px] text-muted">
        <span>{r.trials} trials · seed {r.seed} · leader changed in {(r.leader_changed_fraction * 100).toFixed(1)}% of trials</span>
        <span className={cn("rounded-sm border px-1.5 py-0.5 text-[9.5px] tracking-[0.08em]",
          r.fragile ? "border-amber/40 text-amber" : "border-ok/40 text-ok")} data-testid="stability-fragility">
          {r.fragile ? "SENSITIVE TO TESTED PERTURBATIONS" : "STABLE UNDER TESTED PERTURBATIONS"}
        </span>
      </div>
      <div className="rounded-md border border-amber/40 bg-amber/10 px-3 py-2 text-[11.5px] leading-relaxed text-amber" data-testid="stability-label">
        {r.label}
      </div>
      <ul className="space-y-4">
        {r.frequencies.map((f) => (
          <li key={f.hypothesis_id} className="grid gap-2 border-b border-line-soft pb-4 last:border-0 md:grid-cols-[1fr_180px_180px] md:items-center md:gap-4" data-testid={`stability-row-${f.hypothesis_id}`}>
            <div className="min-w-0">
              <div className="flex items-center gap-2"><span className="num text-[11px] text-muted">base #{f.base_rank}</span><span className="num text-[11px] text-fg2">{f.hypothesis_id}</span></div>
              <p className="truncate text-[12.5px] text-fg" title={f.title}>{f.title}</p>
            </div>
            <div data-testid={`stability-top1-${f.hypothesis_id}`}><FreqBar label="Top-1" value={f.top1_frequency} tone="bg-fg" /></div>
            <div data-testid={`stability-top3-${f.hypothesis_id}`}><FreqBar label="Top-3" value={f.top3_frequency} tone="bg-fg2/70" /></div>
          </li>
        ))}
      </ul>
      <button type="button" onClick={() => setShowSettings(!showSettings)} className="flex items-center gap-1 text-[11.5px] text-muted hover:text-fg2" data-testid="stability-settings-toggle">
        <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", showSettings && "rotate-180")} />Simulation settings &amp; seed
      </button>
      {showSettings && (
        <pre className="overflow-x-auto rounded-md border border-line bg-surface p-3 font-mono text-[10.5px] text-muted" data-testid="stability-settings">
{JSON.stringify({ analysis_id: r.analysis_id, trials: r.trials, seed: r.seed, ...r.settings }, null, 2)}
        </pre>
      )}
      <p className="text-[11px] leading-relaxed text-muted">{r.note}</p>
    </div>
  );
}

export function StabilityPanel({ analysisId }: { analysisId: string }) {
  const m = useStability();
  const [trials, setTrials] = useState(300);
  const [seed, setSeed] = useState(1337);
  return (
    <section className="panel p-5" data-testid="stability-panel">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h3 className="flex items-center gap-2 text-[14px] font-medium text-fg"><Activity className="h-4 w-4 text-fg2" />Rank stability</h3>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-1 font-mono text-[10.5px] text-muted">trials
            <input type="number" min={20} max={2000} value={trials} onChange={(e) => setTrials(Math.max(20, Math.min(2000, Number(e.target.value) || 300)))}
              className="num h-7 w-16 rounded border border-line bg-surface px-1.5 text-[11px] text-fg focus:border-fg/50 focus:outline-none" data-testid="stability-trials" /></label>
          <label className="flex items-center gap-1 font-mono text-[10.5px] text-muted">seed
            <input type="number" min={0} value={seed} onChange={(e) => setSeed(Math.max(0, Number(e.target.value) || 0))}
              className="num h-7 w-20 rounded border border-line bg-surface px-1.5 text-[11px] text-fg focus:border-fg/50 focus:outline-none" data-testid="stability-seed" /></label>
          <Button size="sm" variant="primary" disabled={m.isPending} onClick={() => m.mutate({ analysis_id: analysisId, trials, seed })} data-testid="stability-run">
            {m.isPending ? "Running…" : "Run"}
          </Button>
        </div>
      </div>
      <p className="mb-3 text-[12px] leading-relaxed text-muted">
        Runs {trials} reproducible perturbations of the RCA weights and evidence availability through the real scoring engine, then reports how often each hypothesis lands Top-1 and Top-3.
      </p>
      {m.isPending && <Skeleton className="h-56" />}
      {m.error && <ErrorState error={m.error} title="Stability run failed" onRetry={() => m.mutate({ analysis_id: analysisId, trials, seed })} />}
      {m.data && !m.isPending && <Results r={m.data} />}
      {!m.data && !m.isPending && !m.error && <p className="py-6 text-center text-[12.5px] text-muted" data-testid="stability-empty">Run a simulation to see ranking frequencies.</p>}
    </section>
  );
}
