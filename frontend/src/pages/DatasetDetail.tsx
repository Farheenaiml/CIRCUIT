import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, UploadCloud } from "lucide-react";
import { useAsset, useDataset, useDatasetSeries, useRun, useRuns } from "@/lib/queries";
import { CHART_SERIES_COLORS, cn, fmtDateTime } from "@/lib/utils";
import { fadeUp, stagger } from "@/lib/motion";
import { PageHeader } from "@/components/common/PageHeader";
import { AnimatedTabs } from "@/components/common/AnimatedTabs";
import { SensorChart } from "@/components/common/SensorChart";
import { OriginTag, originKindFor } from "@/components/common/OriginTag";
import { LoadingSkeleton, Skeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { EmptyState } from "@/components/common/EmptyState";
import { Button } from "@/components/ui/button";
import { DetectionControls } from "@/components/detection/DetectionControls";
import { DetectionResults } from "@/components/detection/DetectionResults";
import { RunHistory } from "@/components/detection/RunHistory";
import { LineageList } from "@/components/detection/LineageList";
import { QualityReport } from "./Upload";
import { RcaPanel } from "@/components/rca/RcaPanel";

function Signals({ id, version, runId, names }: { id: string; version?: number; runId: string | null; names: Record<string, string> }) {
  const { data: series, isLoading, error } = useDatasetSeries(id, version);
  const { data: run } = useRun(runId);
  if (isLoading) return <Skeleton className="h-96" />;
  if (error || !series) return <ErrorState error={error} title="Could not load series" />;
  const runMatches = run && run.run.dataset_version_id === series.dataset_version_id;
  return (
    <div className="space-y-3" data-testid="dataset-signals">
      <p className="text-[12px] text-muted">
        {runMatches ? <>Overlay: computed intervals from <span className="num text-fg2">{run.run.id}</span> (red = fault candidate, grey = shutdown).</> : "Run an analysis on this version to overlay computed intervals."}
        {series.downsample_step > 1 && ` Showing every ${series.downsample_step}th point.`} Times in UTC.
      </p>
      <motion.div variants={stagger(0.06)} initial="hidden" animate="show" className="grid gap-3 xl:grid-cols-2">
        {series.channels.map((c, i) => (
          <motion.div key={c.sensor_key} variants={fadeUp} className="rounded-md border border-line-soft bg-surface px-3 pt-2.5">
            <div className="text-[12px] text-fg">{names[c.sensor_key] ?? c.sensor_key}</div>
            <SensorChart testId={`dataset-chart-${c.sensor_key}`} compact height={170} group={`ds-${id}`} timestamps={series.timestamps}
              channels={[{ key: c.sensor_key, name: names[c.sensor_key] ?? c.sensor_key, unit: "", values: c.values, color: CHART_SERIES_COLORS[i % 4] }]}
              intervals={runMatches ? run.intervals.filter((iv) => iv.label === "shutdown" || iv.affected_sensors?.includes(c.sensor_key)) : []}
              markers={runMatches && run.run.trip_at ? [{ at: run.run.trip_at, label: "TRIP", tone: "crit" }] : []} />
          </motion.div>
        ))}
      </motion.div>
    </div>
  );
}

export default function DatasetDetail() {
  const { id = "" } = useParams();
  const { data, isLoading, error, refetch } = useDataset(id);
  const [version, setVersion] = useState<number | undefined>(undefined);
  const [runId, setRunId] = useState<string | null>(null);
  const { data: runs } = useRuns({ dataset_id: id });
  const { data: asset } = useAsset(data?.dataset.asset_id ?? "");
  const series = useDatasetSeries(id, version);

  useEffect(() => {
    if (!data) return;
    const cur = version ?? data.dataset.current_version;
    const vid = data.versions.find((x) => x.version === cur)?.id;
    const matching = (runs?.items ?? []).filter((r) => r.dataset_version_id === vid);
    if (!matching.length) { setRunId((prev) => (prev ? null : prev)); return; }
    setRunId((prev) => (prev && matching.some((r) => r.id === prev) ? prev : matching[0].id));
  }, [data, version, runs]);

  if (isLoading) return <LoadingSkeleton />;
  if (error || !data) return <ErrorState error={error} title="Dataset unavailable" onRetry={() => refetch()} />;
  const ds = data.dataset;
  const current = version ?? ds.current_version;
  const names = Object.fromEntries((asset?.sensors ?? []).map((s) => [s.key, s.name]));
  const units = Object.fromEntries((asset?.sensors ?? []).map((s) => [s.key, s.unit]));
  const v = data.versions.find((x) => x.version === current);

  return (
    <div>
      <Link to="/upload" className="mb-6 inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-fg" data-testid="dataset-back-link"><ArrowLeft className="h-3.5 w-3.5" /> Ingestion</Link>
      <PageHeader
        eyebrow={<span className="flex items-center gap-2"><span className="num normal-case tracking-normal">{ds.id}</span> <OriginTag kind={originKindFor(ds.origin)} /></span>}
        title={ds.name}
        description={<>{asset ? <Link to={`/assets/${asset.id}`} className="text-fg hover:underline">{asset.name}</Link> : "Unlinked dataset"} · {v?.row_count.toLocaleString()} rows · {fmtDateTime(v?.time_start)} → {fmtDateTime(v?.time_end)}</>}
        actions={ds.origin === "uploaded" ? <Button asChild size="sm" variant="secondary"><Link to={`/upload?dataset=${ds.id}`} data-testid="dataset-new-version-link"><UploadCloud /> Upload new version</Link></Button> : undefined}
      />
      {data.versions.length > 1 && (
        <div className="mb-6 flex items-center gap-2" role="radiogroup" aria-label="Dataset version">
          <span className="text-[12px] text-muted">Version</span>
          {data.versions.map((x) => (
            <button key={x.id} role="radio" aria-checked={x.version === current} onClick={() => setVersion(x.version)} data-testid={`dataset-version-${x.version}`}
              className={cn("num rounded-sm border px-2 py-1 text-[11.5px] transition-colors", x.version === current ? "border-fg/50 bg-elevated text-fg" : "border-line text-muted hover:text-fg2")}>
              v{x.version}
            </button>
          ))}
        </div>
      )}
      <AnimatedTabs
        layoutId="dataset-tabs"
        tabs={[
          { id: "signals", label: "Signals", content: <Signals id={id} version={version} runId={runId} names={names} /> },
          { id: "detection", label: "Anomaly detection", count: runs?.total, content: (
            <div className="grid gap-6 2xl:grid-cols-[1fr_320px]">
              <div className="space-y-6">
                <DetectionControls datasetId={id} version={current} onComplete={(d) => setRunId(d.run.id)} />
                <RunResult runId={runId} names={names} units={units} />
              </div>
              <div className="panel h-fit p-5"><h3 className="eyebrow mb-3">Run history</h3><RunHistory datasetId={id} selected={runId} onSelect={setRunId} /></div>
            </div>
          ) },
          { id: "rca", label: "Root-cause findings", content: runId ? <RcaPanel key={runId} runId={runId} hasRun showReviews /> : <EmptyState title="Run anomaly detection first" description="Findings are computed from a detector run on this dataset." testId="dataset-rca-empty" /> },
          { id: "quality", label: "Data quality", content: data.versions.length && current === ds.current_version ? <QualityReport detail={data} /> : <EmptyState title="Quality report shown for the latest version" /> },
          { id: "lineage", label: "Preprocessing lineage", content: (
            <div className="panel max-w-3xl p-6">
              {series.data ? <LineageList steps={series.data.lineage} /> : <Skeleton className="h-60" />}
              <p className="mt-4 border-t border-line-soft pt-3 text-[12px] text-muted">Detector runs apply the same steps, plus an optional rolling median, to the stored raw file. The raw upload is never modified.</p>
            </div>
          ) },
        ]}
      />
    </div>
  );
}

export function RunResult({ runId, names, units }: { runId: string | null; names: Record<string, string>; units: Record<string, string> }) {
  const { data, isLoading, error } = useRun(runId);
  if (!runId) return null;
  if (isLoading) return <Skeleton className="h-72" />;
  if (error || !data) return <ErrorState error={error} title="Could not load run" />;
  return <DetectionResults d={data} names={names} units={units} />;
}
