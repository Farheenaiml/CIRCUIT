import { motion } from "framer-motion";
import { Power } from "lucide-react";
import type { AnomalyInterval, DetectionRunDetail } from "@/lib/types";
import { fadeUp, stagger } from "@/lib/motion";
import { cn, fmtDateTime, fmtNum } from "@/lib/utils";
import { AnimatedTabs } from "@/components/common/AnimatedTabs";
import { AnimatedNumber } from "@/components/common/AnimatedNumber";
import { SensorChart } from "@/components/common/SensorChart";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag } from "@/components/common/OriginTag";
import { EmptyState } from "@/components/common/EmptyState";
import { ContributionBars, LineageList } from "./LineageList";

const DETECTOR_LABEL = { robust_z: "Robust Z-score", isolation_forest: "Isolation Forest" };

function PhaseTag({ iv }: { iv: AnomalyInterval }) {
  if (iv.label === "shutdown") return <span className="rounded-sm border border-line px-1.5 py-[1px] font-mono text-[9.5px] tracking-[0.1em] text-fg2">POST-TRIP · SHUTDOWN</span>;
  const pre = iv.phase === "pre_trip";
  return (
    <span className={cn("rounded-sm border px-1.5 py-[1px] font-mono text-[9.5px] tracking-[0.1em]", pre ? "border-amber/40 text-amber" : "border-line text-fg2")}>
      {pre ? "PRE-TRIP" : iv.phase === "post_trip" ? "POST-TRIP" : "NO TRIP REF"}
    </span>
  );
}

function IntervalCard({ iv, names }: { iv: AnomalyInterval; names: Record<string, string> }) {
  const shutdown = iv.label === "shutdown";
  return (
    <motion.li variants={fadeUp} data-testid={`computed-interval-${iv.id}`}
      className={cn("relative overflow-hidden rounded-md border bg-card p-4 pl-5", shutdown ? "border-line-soft" : "border-line")}>
      <span className={cn("absolute inset-y-0 left-0 w-[3px]", shutdown ? "bg-muted/50" : iv.severity === "high" ? "bg-crit" : iv.severity === "medium" ? "bg-amber" : "bg-fg2")} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="num text-[11px] text-fg2">{iv.id}</span><PhaseTag iv={iv} />
        </div>
        {shutdown ? <span className="flex items-center gap-1.5 text-[11.5px] text-muted"><Power className="h-3 w-3" /> not a fault</span> : <StatusBadge status={iv.severity} />}
      </div>
      <p className="num mt-2 text-[12px] text-fg">{fmtDateTime(iv.start)} → {fmtDateTime(iv.end)}</p>
      <p className="mt-1 text-[12.5px] leading-relaxed text-fg2">{iv.description}</p>
      {!shutdown && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {(iv.affected_sensors ?? []).map((s) => (
            <span key={s} className="rounded-sm bg-elevated px-1.5 py-0.5 text-[11px] text-fg">{names[s] ?? s} <span className="num text-muted">{((iv.contributions?.[s] ?? 0) * 100).toFixed(0)}%</span></span>
          ))}
        </div>
      )}
    </motion.li>
  );
}

export function DetectionSummary({ d }: { d: DetectionRunDetail }) {
  const r = d.run;
  const stats = [
    { label: "Fault intervals", value: r.fault_interval_count, tone: r.fault_interval_count ? "text-crit" : "text-fg" },
    { label: "Shutdown intervals", value: r.shutdown_interval_count, tone: "text-fg" },
    { label: "Flagged points", value: r.flagged_points, tone: "text-fg" },
    { label: "Sensors analysed", value: r.sensors_analysed.length, tone: "text-fg" },
  ];
  return (
    <div data-testid="detection-summary">
      <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-muted">
        <span className="text-fg2">{r.id}</span><span>·</span><span>{DETECTOR_LABEL[r.detector]}</span><span>·</span>
        <span>{r.dataset_version_id}</span><span>·</span><span>{fmtDateTime(r.created_at)}</span><OriginTag kind={r.input_origin === "synthetic_seed" ? "synthetic_input" : "computed"} />
      </div>
      <motion.div variants={stagger(0.05)} initial="hidden" animate="show" className="mt-3 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map((s) => (
          <motion.div key={s.label} variants={fadeUp} className="rounded-md border border-line-soft bg-surface p-3">
            <div className="text-[11.5px] text-muted">{s.label}</div>
            <AnimatedNumber value={s.value} className={cn("num mt-1 block text-[22px] font-semibold", s.tone)} />
          </motion.div>
        ))}
      </motion.div>
      <p className="mt-3 text-[12px] text-muted">
        Trip reference: <span className="num text-fg2">{r.trip_at ? fmtDateTime(r.trip_at) : "none"}</span> ({r.trip_source.replace("_", " ")}) · baseline <span className="num text-fg2">{fmtDateTime(r.baseline_start)} → {fmtDateTime(r.baseline_end)}</span> ({r.baseline_rows} rows) · {r.threshold_basis}
      </p>
      {r.warnings.map((w) => <p key={w} className="mt-1 text-[12px] text-amber">{w}</p>)}
    </div>
  );
}

export function DetectionResults({ d, names = {}, units = {} }: { d: DetectionRunDetail; names?: Record<string, string>; units?: Record<string, string> }) {
  const r = d.run;
  const faults = d.intervals.filter((i) => i.label === "abnormal");
  const shutdowns = d.intervals.filter((i) => i.label === "shutdown");
  const scoreName = r.detector === "robust_z" ? "Max |robust z|" : "Isolation score";
  return (
    <div className="space-y-5" data-testid="detection-results">
      <DetectionSummary d={d} />
      <AnimatedTabs
        layoutId={`det-tabs-${r.id}`}
        tabs={[
          { id: "intervals", label: "Intervals", count: d.intervals.length, content: d.intervals.length ? (
            <motion.ul variants={stagger(0.05)} initial="hidden" animate="show" className="grid gap-3 xl:grid-cols-2">
              {[...faults, ...shutdowns].map((iv) => <IntervalCard key={iv.id} iv={iv} names={names} />)}
            </motion.ul>
          ) : <EmptyState title="No anomalous intervals" description="No operating rows exceeded the threshold for 3+ consecutive points." /> },
          { id: "score", label: "Anomaly score", content: (
            <div className="rounded-md border border-line-soft bg-surface p-3">
              <SensorChart testId="detection-score-chart" height={260} timestamps={d.scores.timestamps}
                channels={[{ key: "score", name: scoreName, unit: "score", values: d.scores.score, threshold: r.threshold }]}
                intervals={d.intervals.map((i) => ({ start: i.start, end: i.end, label: i.label }))}
                markers={r.trip_at ? [{ at: r.trip_at, label: "TRIP", tone: "crit" }] : []} />
            </div>
          ) },
          { id: "contrib", label: "Sensor contributions", content: (
            <div className="grid gap-6 lg:grid-cols-[1fr_1fr]">
              <div className="panel p-5">
                <h4 className="eyebrow mb-4">Share of |z| inside fault intervals</h4>
                <ContributionBars contributions={r.contributions} names={names} testId="run-contributions" />
              </div>
              <p className="text-[12.5px] leading-relaxed text-muted">Statistical contribution = each sensor's share of the summed absolute robust z-scores across all flagged points. It describes which signals moved most relative to their own baseline; it is not a causal attribution.</p>
            </div>
          ) },
          { id: "baseline", label: "Baseline & lineage", content: (
            <div className="grid gap-6 xl:grid-cols-2">
              <div className="panel overflow-hidden">
                <div className="border-b border-line px-4 py-3 eyebrow">Baseline statistics (fitted on baseline rows only)</div>
                <table className="w-full text-left text-[12px]" data-testid="baseline-table">
                  <thead className="text-muted"><tr><th className="px-4 py-2 font-medium">Sensor</th><th className="px-2 py-2 text-right font-medium">Median</th><th className="px-2 py-2 text-right font-medium">MAD</th><th className="px-4 py-2 text-right font-medium">Scale</th></tr></thead>
                  <tbody>
                    {r.baselines.map((b) => (
                      <tr key={b.sensor} className="border-t border-line-soft">
                        <td className="px-4 py-2 text-fg">{names[b.sensor] ?? b.sensor}</td>
                        <td className="num px-2 py-2 text-right text-fg2">{fmtNum(b.median, 3)} {units[b.sensor] ?? ""}</td>
                        <td className="num px-2 py-2 text-right text-fg2">{fmtNum(b.mad, 4)}</td>
                        <td className="num px-4 py-2 text-right text-muted">{fmtNum(b.scale_used, 4)} · {b.scale_method}</td>
                      </tr>
                    ))}
                    {r.sensors_skipped.map((s) => (
                      <tr key={s.sensor} className="border-t border-line-soft" data-testid={`skipped-sensor-${s.sensor}`}>
                        <td className="px-4 py-2 text-fg2">{names[s.sensor] ?? s.sensor}</td>
                        <td colSpan={3} className="px-4 py-2 text-right text-amber">skipped — {s.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="panel p-5">
                <h4 className="eyebrow mb-2">Preprocessing lineage</h4>
                <LineageList steps={r.lineage} testId="run-lineage" />
              </div>
            </div>
          ) },
        ]}
      />
    </div>
  );
}
