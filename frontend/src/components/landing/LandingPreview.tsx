import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import { useCaseDetail, useSeries } from "@/lib/queries";
import { fadeUp, stagger } from "@/lib/motion";
import { SensorChart } from "@/components/common/SensorChart";
import { OriginTag } from "@/components/common/OriginTag";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Skeleton } from "@/components/common/LoadingSkeleton";
import { COLORS } from "@/lib/utils";

export function LandingPreview({ caseId }: { caseId: string | null }) {
  const { data } = useCaseDetail(caseId ?? "");
  const sensors = data?.asset.sensors.slice(0, 2) ?? [];
  const { data: series } = useSeries(data?.asset.id, { sensors: sensors.map((s) => s.key).join(","), max_points: 300 });

  return (
    <section id="preview" className="border-b border-line bg-surface">
      <div className="mx-auto max-w-[1440px] px-6 py-24 lg:px-12 lg:py-28">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div>
            <div className="eyebrow flex items-center gap-2">Live from the API <OriginTag kind="synthetic" /></div>
            <h2 className="mt-4 text-3xl font-semibold tracking-tight text-fg sm:text-4xl">The seeded compressor case.</h2>
            <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-fg2">A reproducible demonstration incident (fixed seed 42). Signals, intervals and evidence below are generated data, not field measurements.</p>
          </div>
          {data && (
            <Link to={`/investigations/${data.case.id}`} data-testid="landing-preview-open-case" className="group flex items-center gap-2 text-[13px] text-fg hover:text-white">
              Open {data.case.id} <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
            </Link>
          )}
        </div>
        <div className="mt-12 grid gap-4 lg:grid-cols-[2fr_1fr]">
          <div className="panel p-5">
            {data && series ? (
              <>
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <span className="num text-[12px] text-fg2">{data.asset.tag}</span>
                    <span className="text-[14px] font-medium text-fg">{data.case.title}</span>
                  </div>
                  <StatusBadge status={data.case.severity === "critical" ? "critical" : data.case.status} />
                </div>
                <SensorChart
                  testId="landing-preview-chart"
                  height={300}
                  timestamps={series.timestamps}
                  channels={series.channels.map((c, i) => ({
                    key: c.sensor_key, unit: c.unit, values: c.values, color: i === 0 ? COLORS.fg : COLORS.amber,
                    name: sensors.find((s) => s.key === c.sensor_key)?.name ?? c.sensor_key,
                  }))}
                  intervals={data.anomalies.filter((a) => a.sensor_key === sensors[0]?.key || a.label === "normal")}
                  markers={data.case.downtime_start ? [{ at: data.case.downtime_start, label: "TRIP", tone: "crit" }] : []}
                />
              </>
            ) : <Skeleton className="h-[340px]" />}
          </div>
          <motion.div variants={stagger(0.08)} initial="hidden" whileInView="show" viewport={{ once: true }} className="space-y-3">
            {(data?.hypotheses ?? []).map((h, i) => (
              <motion.div key={h.id} variants={fadeUp} className="panel p-4">
                <div className="flex items-center justify-between gap-3">
                  <span className="text-[13.5px] font-medium text-fg">H{i + 1} · {h.title}</span>
                  <span className="num text-[13px] text-fg2">{Math.round(h.prior_score * 100)}%</span>
                </div>
                <div className="mt-3 h-1 overflow-hidden rounded-full bg-elevated">
                  <motion.div className="h-full bg-fg" initial={{ width: 0 }} whileInView={{ width: `${h.prior_score * 100}%` }} viewport={{ once: true }} transition={{ duration: 0.9, delay: i * 0.1 }} />
                </div>
                <div className="mt-2 flex items-center justify-between font-mono text-[10.5px] text-muted">
                  <span>{h.supporting_evidence_ids.length} supporting · {h.contradicting_evidence_ids.length} contradicting</span>
                  <OriginTag kind="prior" />
                </div>
              </motion.div>
            ))}
            {!data && Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24" />)}
          </motion.div>
        </div>
      </div>
    </section>
  );
}
