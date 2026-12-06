import { Link, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, ArrowRight, Wrench } from "lucide-react";
import { useAsset, useDatasets, useMaintenance, useSeries } from "@/lib/queries";
import { fadeUp, stagger, ease } from "@/lib/motion";
import { CHART_SERIES_COLORS, fmtDate, fmtDateTime, fmtNum, imageSrc } from "@/lib/utils";
import { SensorChart } from "@/components/common/SensorChart";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag, originKindFor } from "@/components/common/OriginTag";
import { LoadingSkeleton, Skeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { EmptyState } from "@/components/common/EmptyState";

function Spec({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line-soft py-2.5">
      <dt className="text-[12.5px] text-muted">{label}</dt>
      <dd className="num text-right text-[12.5px] text-fg">{value}</dd>
    </div>
  );
}

export default function AssetDetail() {
  const { id = "" } = useParams();
  const { data: asset, isLoading, error, refetch } = useAsset(id);
  const { data: series, isLoading: sLoading } = useSeries(asset?.id, { max_points: 400 });
  const { data: maint } = useMaintenance(id);
  const { data: datasets } = useDatasets(id);

  if (isLoading) return <LoadingSkeleton />;
  if (error || !asset) return <ErrorState error={error} title="Asset unavailable" onRetry={() => refetch()} />;

  return (
    <div className="space-y-8">
      <Link to="/assets" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-fg" data-testid="asset-back-link"><ArrowLeft className="h-3.5 w-3.5" /> Assets</Link>
      <motion.section variants={stagger(0.08)} initial="hidden" animate="show" className="grid gap-6 lg:grid-cols-[1.35fr_1fr]">
        <motion.div variants={fadeUp} className="relative overflow-hidden rounded-lg border border-line">
          <motion.img
            key={asset.image_key}
            src={imageSrc(asset.image_key)}
            alt={asset.name}
            data-testid="asset-detail-image"
            initial={{ opacity: 0, scale: 1.05 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 1.1, ease }}
            className="mono-img h-[380px] w-full object-cover"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-bg via-bg/30 to-transparent" />
          <div className="absolute inset-x-0 bottom-0 p-6">
            <div className="flex items-center gap-2"><StatusBadge status={asset.status} /><OriginTag kind="synthetic" /></div>
            <h1 className="mt-3 text-3xl font-semibold tracking-tight text-fg sm:text-4xl" data-testid="page-title">{asset.name}</h1>
            <p className="num mt-2 text-[12.5px] text-fg2">{asset.tag} · {asset.site} · {asset.area}</p>
          </div>
        </motion.div>
        <motion.div variants={fadeUp} className="panel p-6">
          <h2 className="eyebrow mb-3">Machine specifications</h2>
          <p className="mb-4 text-[13.5px] leading-relaxed text-fg2">{asset.description}</p>
          <dl data-testid="asset-specs">
            <Spec label="Type" value={asset.asset_type} />
            <Spec label="Manufacturer / model" value={`${asset.manufacturer} ${asset.model}`} />
            <Spec label="Serial" value={asset.serial_number} />
            <Spec label="Commissioned" value={asset.commissioned} />
            <Spec label="Rated power" value={asset.rated_power_kw ? `${fmtNum(asset.rated_power_kw, 0)} kW` : "—"} />
            <Spec label="Criticality" value={asset.criticality} />
            {Object.entries(asset.specs).map(([k, v]) => <Spec key={k} label={k} value={v} />)}
          </dl>
          {asset.open_case_ids.length > 0 && (
            <div className="mt-5 space-y-2">
              {asset.open_case_ids.map((cid) => (
                <Link key={cid} to={`/investigations/${cid}`} data-testid={`asset-open-case-${cid}`} className="group flex items-center justify-between rounded-md border border-amber/30 bg-amber-bg/60 px-3 py-2 text-[13px] text-amber">
                  <span>Open investigation <span className="num">{cid}</span></span><ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
                </Link>
              ))}
            </div>
          )}
        </motion.div>
      </motion.section>

      <section className="panel p-6" data-testid="asset-sensor-section">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-[15px] font-medium text-fg">Sensor channels</h2>
          {series && <span className="flex items-center gap-2 font-mono text-[11px] text-muted">{series.dataset_id} <OriginTag kind={originKindFor(series.origin)} /></span>}
        </div>
        {sLoading ? <Skeleton className="h-64" /> : !series ? (
          <EmptyState title="No telemetry ingested" description="Upload a CSV for this asset on the Ingestion page." />
        ) : (
          <div className="grid gap-6 xl:grid-cols-2">
            {asset.sensors.map((s, i) => {
              const ch = series.channels.find((c) => c.sensor_key === s.key);
              if (!ch) return null;
              return (
                <div key={s.key} className="rounded-md border border-line-soft bg-surface p-4">
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-[13px] text-fg">{s.name}</span>
                    <span className="num text-[11px] text-muted">normal {s.normal_min}–{s.normal_max} {s.unit}</span>
                  </div>
                  <SensorChart
                    testId={`asset-chart-${s.key}`}
                    compact
                    height={180}
                    group={`asset-${asset.id}`}
                    timestamps={series.timestamps}
                    channels={[{ key: s.key, name: s.name, unit: s.unit, values: ch.values, band: [s.normal_min, s.normal_max], color: CHART_SERIES_COLORS[i % 4] }]}
                  />
                </div>
              );
            })}
          </div>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <section className="panel p-6" data-testid="asset-maintenance-history">
          <h2 className="mb-4 text-[15px] font-medium text-fg">Maintenance history</h2>
          {!maint?.items.length ? <EmptyState title="No maintenance records" /> : (
            <ul className="divide-y divide-line-soft">
              {maint.items.map((m) => (
                <li key={m.id} className="flex gap-4 py-3.5">
                  <Wrench className="mt-0.5 h-4 w-4 shrink-0 text-muted" />
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-fg2">
                      <span>{m.work_order}</span><span className="text-muted">·</span><span className="uppercase">{m.event_type}</span><span className="text-muted">·</span><span>{fmtDateTime(m.performed_at)}</span>
                    </div>
                    <p className="mt-1 text-[13px] leading-relaxed text-fg">{m.description}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="panel p-6" data-testid="asset-datasets">
          <h2 className="mb-4 text-[15px] font-medium text-fg">Datasets</h2>
          {!datasets?.items.length ? <EmptyState title="No datasets" /> : (
            <ul className="space-y-2">
              {datasets.items.map((ds) => (
                <li key={ds.id} className="rounded-md border border-line-soft bg-surface p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="num text-[11.5px] text-fg2">{ds.id}</span>
                    <OriginTag kind={originKindFor(ds.origin)} />
                  </div>
                  <p className="mt-1 text-[13px] text-fg">{ds.name}</p>
                  <p className="num mt-0.5 text-[11px] text-muted">v{ds.current_version} · {fmtDate(ds.created_at)}</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
