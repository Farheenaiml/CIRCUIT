import { useEffect, useMemo, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import type { RcaAnalysis, ReplayBundle, ReplayEvidence } from "@/lib/types";
import { useReplay, useReplayRca } from "@/lib/queries";
import { cn, fmtDateTime, CHART_SERIES_COLORS } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { SensorChart } from "@/components/common/SensorChart";
import { OriginTag } from "@/components/common/OriginTag";
import { Skeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { EmptyState } from "@/components/common/EmptyState";

const POL = { supports: "text-ok", contradicts: "text-crit", neutral: "text-muted" } as Record<string, string>;

function before(a: string | null, t: number): boolean {
  return a === null || new Date(a).getTime() <= t;
}

function EvidenceRow({ e }: { e: ReplayEvidence }) {
  return (
    <li className="border-b border-line-soft py-2.5 last:border-0" data-testid={`replay-evidence-${e.evidence_id}`}>
      <div className="flex items-center gap-2">
        <span className="num text-[11px] text-fg2">{e.evidence_id}</span>
        <span className={cn("font-mono text-[9px] uppercase tracking-[0.08em]", POL[e.polarity])}>{e.polarity}</span>
        {e.future_only && <span className="rounded-sm border border-amber/40 px-1 font-mono text-[8.5px] text-amber">POST-TRIP</span>}
      </div>
      <p className="mt-0.5 text-[12px] text-fg">{e.title}</p>
      <p className="mt-0.5 text-[11.5px] leading-snug text-muted">{e.summary}</p>
      <p className="num mt-0.5 text-[9.5px] text-muted">available {fmtDateTime(e.available_at) || "from start"}</p>
    </li>
  );
}

function Player({ bundle }: { bundle: ReplayBundle }) {
  const ts = bundle.sensors.timestamps;
  const times = useMemo(() => ts.map((t) => new Date(t).getTime()), [ts]);
  const [idx, setIdx] = useState(ts.length - 1);
  const [playing, setPlaying] = useState(false);
  const timer = useRef<number | null>(null);
  const historical = useReplayRca();
  const now = times[idx] ?? 0;

  useEffect(() => {
    if (!playing) return;
    timer.current = window.setInterval(() => {
      setIdx((i) => {
        if (i >= ts.length - 1) { setPlaying(false); return i; }
        return i + 1;
      });
    }, 90);
    return () => { if (timer.current) window.clearInterval(timer.current); };
  }, [playing, ts.length]);

  const tripReached = bundle.trip_at ? new Date(bundle.trip_at).getTime() <= now : false;
  const channels = bundle.sensors.channels.map((c, i) => ({
    key: c.sensor_key, name: c.name, unit: c.unit, color: CHART_SERIES_COLORS[i % CHART_SERIES_COLORS.length],
    values: c.values.map((v, j) => (j <= idx ? v : null)),
  }));
  const curIso = ts[idx];
  const visIntervals = bundle.intervals
    .filter((iv) => new Date(iv.start).getTime() <= now)
    .map((iv) => ({ start: iv.start, end: new Date(iv.end).getTime() <= now ? iv.end : curIso, label: iv.label as "normal" | "abnormal" | "shutdown", sensor_key: iv.sensor_key }));

  const visibleEv = bundle.evidence.filter((e) => before(e.available_at, now));
  const events = bundle.events.filter((e) => before(e.available_at, now));
  const recompute = () => curIso && historical.mutate({ caseId: bundle.case_id, t: curIso });

  return (
    <div className="space-y-4" data-testid="replay-player">
      <div className="rounded-md border border-amber/40 bg-amber/10 px-3 py-2 text-[12px] leading-relaxed text-amber" data-testid="replay-disclaimer">
        {bundle.ranking_disclaimer}
      </div>
      <div className="panel p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Button size="sm" variant="ghost" onClick={() => setIdx(0)} aria-label="Restart" data-testid="replay-restart"><SkipBack /></Button>
            <Button size="sm" variant="primary" onClick={() => { if (idx >= ts.length - 1) setIdx(0); setPlaying((p) => !p); }} data-testid="replay-playpause">
              {playing ? <Pause /> : <Play />}{playing ? "Pause" : "Play"}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setIdx(ts.length - 1)} aria-label="To end" data-testid="replay-end"><SkipForward /></Button>
          </div>
          <div className="flex items-center gap-2 font-mono text-[11.5px]">
            <span className="text-fg" data-testid="replay-clock">{fmtDateTime(curIso)}</span>
            {tripReached && <span className="rounded-sm border border-crit/40 px-1.5 text-crit">TRIPPED</span>}
            <OriginTag kind="synthetic" />
            {bundle.dataset_version_id && <span className="num text-muted">{bundle.dataset_version_id}</span>}
          </div>
        </div>
        <input type="range" min={0} max={ts.length - 1} value={idx} onChange={(e) => { setPlaying(false); setIdx(Number(e.target.value)); }}
          className="w-full accent-fg" aria-label="Replay time" data-testid="replay-scrubber" />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
        <motion.div layout className="grid gap-3 lg:grid-cols-2">
          {channels.map((c) => (
            <div key={c.key} className="rounded-md border border-line-soft bg-surface px-3 pt-2.5">
              <div className="text-[12px] text-fg">{c.name}</div>
              <SensorChart testId={`replay-chart-${c.key}`} compact height={150} group={`replay-${bundle.case_id}`} timestamps={ts}
                channels={[{ key: c.key, name: c.name, unit: c.unit, values: c.values, color: c.color }]}
                intervals={visIntervals.filter((iv) => iv.label === "shutdown" || iv.sensor_key === c.key)}
                markers={[
                  ...(tripReached && bundle.trip_at ? [{ at: bundle.trip_at, label: "TRIP", tone: "crit" as const }] : []),
                  { at: curIso, label: "NOW", tone: "amber" as const },
                ]} />
            </div>
          ))}
        </motion.div>

        <div className="space-y-4">
          <section className="panel p-4" data-testid="replay-events">
            <h3 className="eyebrow mb-2">Event rail <span className="num text-muted">({events.length}/{bundle.events.length})</span></h3>
            <ul className="max-h-48 space-y-1.5 overflow-y-auto pr-1">
              {events.map((e, i) => (
                <li key={`${e.ref_id}-${i}`} className="flex items-baseline gap-2 text-[11.5px]">
                  <span className="num shrink-0 text-muted">{fmtDateTime(e.at)}</span>
                  <span className="text-fg2">{e.label}</span>
                </li>
              ))}
              {!events.length && <li className="text-[12px] text-muted">Nothing recorded yet at this time.</li>}
            </ul>
          </section>
          <section className="panel p-4" data-testid="replay-evidence-panel">
            <h3 className="eyebrow mb-2">Evidence available <span className="num text-muted">({visibleEv.length}/{bundle.evidence.length})</span></h3>
            <p className="mb-2 text-[11px] leading-snug text-muted">Only evidence knowable by {fmtDateTime(curIso)} is shown. Later findings are withheld entirely until their time.</p>
            <ul className="max-h-[420px] overflow-y-auto pr-1">
              {visibleEv.map((e) => <EvidenceRow key={e.evidence_id} e={e} />)}
              {!visibleEv.length && <li className="py-3 text-[12px] text-muted">No evidence available yet at this time.</li>}
            </ul>
            {bundle.evidence.length - visibleEv.length > 0 && (
              <p className="mt-2 border-t border-line-soft pt-2 font-mono text-[10.5px] text-muted" data-testid="replay-hidden-count">
                {bundle.evidence.length - visibleEv.length} later finding(s) withheld until available
              </p>
            )}
          </section>
        </div>
      </div>
      <section className="panel p-4" data-testid="replay-historical-rca">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="eyebrow">Retrospective ranking</h3>
            <p className="mt-1 text-[11.5px] text-muted">Recalculates the deterministic RCA using only data available by the selected time. This is not a historical prediction or stored ranking.</p>
          </div>
          <Button size="sm" variant="secondary" disabled={!curIso || historical.isPending} onClick={recompute} data-testid="replay-recompute-rca">
            {historical.isPending ? "Recomputing…" : "Recompute at playhead"}
          </Button>
        </div>
        {historical.error && <div className="mt-3"><ErrorState error={historical.error} title="Historical recomputation failed" onRetry={recompute} /></div>}
        {historical.data && <HistoricalRanking analysis={historical.data} />}
      </section>
    </div>
  );
}

function HistoricalRanking({ analysis }: { analysis: RcaAnalysis }) {
  return (
    <div className="mt-4 border-t border-line-soft pt-3" data-testid="replay-historical-ranking">
      <p className="num mb-2 text-[10.5px] text-muted">Computed for {fmtDateTime(analysis.reference_time)} · {analysis.dataset_version_id} · not persisted</p>
      <ul className="divide-y divide-line-soft">
        {analysis.hypotheses.map((h) => (
          <li key={h.hypothesis_id} className="py-2">
            <div className="flex items-center justify-between gap-3 text-[12px]">
              <span className="text-fg">{h.rank}. {h.title}</span>
              <span className="num shrink-0 text-fg2">{h.score.toFixed(2)} · {h.confidence}</span>
            </div>
            {!!h.citations.length && <p className="num mt-1 text-[10px] text-muted">Citations: {h.citations.map((c) => c.ref_id).join(", ")}</p>}
          </li>
        ))}
      </ul>
      {analysis.warnings.map((warning) => <p key={warning} className="mt-2 text-[10.5px] leading-relaxed text-amber">{warning}</p>)}
    </div>
  );
}

export function IncidentReplay({ caseId }: { caseId: string }) {
  const { data, isLoading, error, refetch } = useReplay(caseId);
  if (isLoading) return <Skeleton className="h-96" />;
  if (error || !data) return <ErrorState error={error} title="Replay unavailable" onRetry={() => refetch()} />;
  if (!data.sensors.timestamps.length) return <EmptyState title="No sensor data to replay" description="This case has no linked telemetry." testId="replay-empty" />;
  return <Player bundle={data} />;
}
