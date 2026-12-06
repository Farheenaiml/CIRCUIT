import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { Activity, AlertTriangle, ArrowRight, Boxes, FolderSearch, Layers, UploadCloud } from "lucide-react";
import { useCaseDetail, useDashboard, useSeries } from "@/lib/queries";
import type { AssetStatus, DashboardSummary } from "@/lib/types";
import { fadeUp, stagger } from "@/lib/motion";
import { COLORS, cn, fmtDateTime, imageSrc } from "@/lib/utils";
import { PageHeader } from "@/components/common/PageHeader";
import { MetricCard } from "@/components/common/MetricCard";
import { SensorChart } from "@/components/common/SensorChart";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag } from "@/components/common/OriginTag";
import { InvestigationTimeline } from "@/components/common/InvestigationTimeline";
import { LoadingSkeleton, Skeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { EmptyState } from "@/components/common/EmptyState";
import { Button } from "@/components/ui/button";

const STATUS_ORDER: AssetStatus[] = ["critical", "attention", "operational", "offline"];
const STATUS_BAR: Record<AssetStatus, string> = { critical: "bg-crit", attention: "bg-amber", operational: "bg-ok", offline: "bg-muted" };

function Panel({ title, action, children, className, testId }: { title: string; action?: React.ReactNode; children: React.ReactNode; className?: string; testId: string }) {
  return (
    <motion.section variants={fadeUp} data-testid={testId} className={cn("panel flex flex-col p-5", className)}>
      <div className="mb-4 flex items-center justify-between gap-2">
        <h2 className="text-[14px] font-medium text-fg">{title}</h2>
        {action}
      </div>
      {children}
    </motion.section>
  );
}

function FeaturedTrend({ caseId }: { caseId: string }) {
  const { data } = useCaseDetail(caseId);
  const sensors = data?.asset.sensors.slice(0, 2) ?? [];
  const { data: series } = useSeries(data?.asset.id, { sensors: sensors.map((s) => s.key).join(","), max_points: 360 });
  if (!data || !series) return <Skeleton className="h-[300px]" />;
  return (
    <>
      <div className="mb-2 flex flex-wrap items-center gap-3">
        <Link to={`/investigations/${data.case.id}`} className="num text-[12px] text-fg2 hover:text-fg">{data.case.id}</Link>
        <span className="text-[13.5px] text-fg">{data.case.title}</span>
        <StatusBadge status={data.case.status} />
      </div>
      <SensorChart
        testId="dashboard-sensor-trend-chart"
        height={290}
        timestamps={series.timestamps}
        channels={series.channels.map((c, i) => ({
          key: c.sensor_key, unit: c.unit, values: c.values, color: i === 0 ? COLORS.fg : COLORS.amber,
          name: sensors.find((s) => s.key === c.sensor_key)?.name ?? c.sensor_key,
        }))}
        intervals={data.anomalies.filter((a) => a.sensor_key === sensors[0]?.key || a.label === "normal")}
        markers={data.case.downtime_start ? [{ at: data.case.downtime_start, label: "TRIP", tone: "crit" }] : []}
      />
    </>
  );
}

function StatusOverview({ d }: { d: DashboardSummary }) {
  return (
    <div className="space-y-5">
      <div className="flex h-2 overflow-hidden rounded-full bg-elevated">
        {STATUS_ORDER.map((s) => (
          <motion.div key={s} className={STATUS_BAR[s]} initial={{ width: 0 }} animate={{ width: `${(d.status_counts[s] / Math.max(1, d.total_assets)) * 100}%` }} transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }} />
        ))}
      </div>
      <ul className="grid grid-cols-2 gap-3">
        {STATUS_ORDER.map((s) => (
          <li key={s} className="flex items-center justify-between rounded-md border border-line-soft bg-surface px-3 py-2.5" data-testid={`status-count-${s}`}>
            <StatusBadge status={s} />
            <span className="num text-[18px] font-semibold text-fg">{d.status_counts[s]}</span>
          </li>
        ))}
      </ul>
      <div className="space-y-2">
        {d.attention_assets.map((a) => (
          <Link key={a.id} to={`/assets/${a.id}`} data-testid={`attention-asset-${a.id}`} className="group flex items-center gap-3 rounded-md border border-line-soft p-2 transition-colors hover:bg-elevated">
            <img src={imageSrc(a.image_key)} alt="" className="mono-img h-11 w-16 rounded-sm object-cover" />
            <div className="min-w-0 flex-1">
              <div className="truncate text-[13px] text-fg">{a.name}</div>
              <div className="num text-[11px] text-muted">{a.tag} · crit. {a.criticality}</div>
            </div>
            <StatusBadge status={a.status} />
          </Link>
        ))}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const { data: d, isLoading, error, refetch } = useDashboard();
  if (isLoading) return <LoadingSkeleton />;
  if (error || !d) return <ErrorState error={error} onRetry={() => refetch()} />;

  return (
    <div>
      <PageHeader
        eyebrow={<span className="flex items-center gap-2">Command center <OriginTag kind="demo" /> <span className="normal-case tracking-normal">seed {d.seed_version}</span></span>}
        title="Overview"
        description="Fleet status and open investigations. Counts are computed live from the stored seeded records — nothing on this page is randomised."
        actions={
          <>
            <Button asChild variant="secondary" size="sm"><Link to="/upload" data-testid="quick-action-upload"><UploadCloud /> Upload dataset</Link></Button>
            {d.featured_case_id && <Button asChild variant="primary" size="sm"><Link to={`/investigations/${d.featured_case_id}`} data-testid="quick-action-open-case"><FolderSearch /> Open active case</Link></Button>}
          </>
        }
      />
      <motion.div variants={stagger(0.06)} initial="hidden" animate="show" className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard testId="metric-total-assets" label="Total assets" value={d.total_assets} icon={<Boxes />} hint="Registered in asset registry" />
          <MetricCard testId="metric-open-investigations" label="Open investigations" value={d.open_investigations} icon={<FolderSearch />} tone="amber" hint="Open + in review" />
          <MetricCard testId="metric-assets-attention" label="Assets needing attention" value={d.assets_needing_attention} icon={<AlertTriangle />} tone="crit" hint="Critical or attention status" />
          <MetricCard testId="metric-downtime-hours" label="Downtime under investigation" value={d.downtime_hours_open} digits={1} unit="h" icon={<Activity />} hint={`${d.total_evidence_items} evidence items on file`} />
        </div>

        <div className="grid gap-6 xl:grid-cols-[2fr_1fr]">
          <Panel testId="dashboard-sensor-trend" title="Sensor trend preview" action={<OriginTag kind="synthetic" />}>
            {d.featured_case_id ? <FeaturedTrend caseId={d.featured_case_id} /> : <EmptyState title="No active case" />}
          </Panel>
          <Panel testId="dashboard-asset-status" title="Asset status overview" action={<Link to="/assets" className="text-[12px] text-muted hover:text-fg">Registry →</Link>}>
            <StatusOverview d={d} />
          </Panel>
        </div>

        <div className="grid gap-6 lg:grid-cols-2 xl:grid-cols-3">
          <Panel testId="dashboard-latest-anomalies" title="Latest anomalies" action={<span className="font-mono text-[10px] text-muted">SEEDED LABELS</span>}>
            <ul className="divide-y divide-line-soft">
              {d.latest_anomalies.map((a) => (
                <li key={a.id} className="py-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="num text-[11.5px] text-fg2">{a.id}</span>
                    <StatusBadge status={a.severity} />
                  </div>
                  <p className="mt-1.5 text-[13px] leading-snug text-fg">{a.description}</p>
                  <p className="num mt-1 text-[11px] text-muted">{a.sensor_key} · {fmtDateTime(a.start)}</p>
                </li>
              ))}
            </ul>
          </Panel>
          <Panel testId="dashboard-recent-investigations" title="Recent investigations" action={<Link to="/investigations" className="text-[12px] text-muted hover:text-fg">All →</Link>}>
            <ul className="space-y-2">
              {d.recent_investigations.map((c) => (
                <li key={c.id}>
                  <Link to={`/investigations/${c.id}`} data-testid={`recent-case-${c.id}`} className="group block rounded-md border border-line-soft p-3 transition-colors hover:bg-elevated">
                    <div className="flex items-center justify-between gap-2">
                      <span className="num text-[11.5px] text-fg2">{c.id}</span>
                      <StatusBadge status={c.status} />
                    </div>
                    <div className="mt-1.5 flex items-center justify-between gap-2">
                      <span className="text-[13.5px] text-fg">{c.title}</span>
                      <ArrowRight className="h-3.5 w-3.5 shrink-0 text-muted transition-transform group-hover:translate-x-0.5" />
                    </div>
                    <div className="num mt-1 text-[11px] text-muted">{c.hypothesis_count} hypotheses · {c.evidence_count} evidence · {fmtDateTime(c.opened_at)}</div>
                  </Link>
                </li>
              ))}
            </ul>
          </Panel>
          <Panel testId="dashboard-activity" title="Investigation activity" className="lg:col-span-2 xl:col-span-1" action={<Layers className="h-4 w-4 text-muted" />}>
            <InvestigationTimeline variant="log" events={d.activity} />
          </Panel>
        </div>
      </motion.div>
    </div>
  );
}
