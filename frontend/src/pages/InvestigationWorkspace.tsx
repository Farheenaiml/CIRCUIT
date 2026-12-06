import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { Panel, PanelGroup, PanelResizeHandle, type ImperativePanelHandle } from "react-resizable-panels";
import { PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen } from "lucide-react";
import { useCaseDetail, useCases, useRun, useRuns, useSeries } from "@/lib/queries";
import type { CaseDetail, DetectionRunDetail } from "@/lib/types";
import { DetectionControls } from "@/components/detection/DetectionControls";
import { RunHistory } from "@/components/detection/RunHistory";
import { RunResult } from "./DatasetDetail";
import { RcaPanel } from "@/components/rca/RcaPanel";
import { ReviewPanel } from "@/components/agents/ReviewPanel";
import { useUI } from "@/store/ui";
import { cn, fmtDateTime, fmtNum, imageSrc, CHART_SERIES_COLORS } from "@/lib/utils";
import { stagger } from "@/lib/motion";
import { SensorChart } from "@/components/common/SensorChart";
import { HypothesisCard } from "@/components/common/HypothesisCard";
import { EvidenceCard } from "@/components/common/EvidenceCard";
import { EvidenceDrawer } from "@/components/common/EvidenceDrawer";
import { EvidenceGraph } from "@/components/common/EvidenceGraph";
import { InvestigationTimeline } from "@/components/common/InvestigationTimeline";
import { AnimatedTabs } from "@/components/common/AnimatedTabs";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag } from "@/components/common/OriginTag";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorState } from "@/components/common/ErrorState";
import { LoadingSkeleton, Skeleton } from "@/components/common/LoadingSkeleton";
import { CaseSubNav } from "./CaseModules";

function useIsWide(min = 1024) {
  const [wide, setWide] = useState(() => window.innerWidth >= min);
  useEffect(() => {
    const onResize = () => setWide(window.innerWidth >= min);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [min]);
  return wide;
}

function LeftPanel({ d }: { d: CaseDetail }) {
  const { data: cases } = useCases();
  return (
    <div className="space-y-6 p-4" data-testid="workspace-left-panel">
      <Link to={`/assets/${d.asset.id}`} className="group block overflow-hidden rounded-md border border-line" data-testid="workspace-asset-link">
        <img src={imageSrc(d.asset.image_key)} alt={d.asset.name} className="h-28 w-full object-cover transition-transform duration-500 group-hover:scale-105" />
        <div className="p-3">
          <div className="flex items-center justify-between gap-2"><span className="num text-[11.5px] text-fg2">{d.asset.tag}</span><StatusBadge status={d.asset.status} /></div>
          <p className="mt-1 text-[13px] leading-snug text-fg">{d.asset.name}</p>
        </div>
      </Link>
      <div>
        <h3 className="eyebrow mb-2">Cases</h3>
        <ul className="space-y-1">
          {cases?.items.map((c) => (
            <li key={c.id}>
              <Link to={`/investigations/${c.id}`} data-testid={`workspace-case-link-${c.id}`}
                className={cn("block rounded-md px-2.5 py-2 transition-colors", c.id === d.case.id ? "bg-elevated" : "hover:bg-card")}>
                <div className="flex items-center justify-between gap-2">
                  <span className="num whitespace-nowrap text-[11px] text-fg2">{c.id}</span>
                  <span title={c.status} className={cn("h-1.5 w-1.5 shrink-0 rounded-full", c.status === "open" ? "bg-amber" : c.status === "in_review" ? "bg-info" : "bg-muted")} />
                </div>
                <p className="mt-0.5 truncate text-[12.5px] text-fg">{c.title}</p>
              </Link>
            </li>
          ))}
        </ul>
      </div>
      <div>
        <h3 className="eyebrow mb-2">Sensor channels</h3>
        <ul className="space-y-1.5">
          {d.asset.sensors.map((s) => (
            <li key={s.key} className="flex items-center justify-between gap-2 text-[12px]">
              <span className="truncate text-fg2">{s.name}</span><span className="num shrink-0 text-muted">{s.unit}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Signals({ d, computed }: { d: CaseDetail; computed?: DetectionRunDetail }) {
  const { data: series, isLoading } = useSeries(d.asset.id, { max_points: 450 });
  if (isLoading) return <Skeleton className="h-96" />;
  if (!series) return <EmptyState title="No telemetry for this asset" />;
  const markers = d.case.downtime_start ? [{ at: d.case.downtime_start, label: "TRIP", tone: "crit" as const }] : [];
  return (
    <div className="space-y-3" data-testid="workspace-signals">
      {d.asset.sensors.map((s, i) => {
        const ch = series.channels.find((c) => c.sensor_key === s.key);
        if (!ch) return null;
        return (
          <div key={s.key} className="rounded-md border border-line-soft bg-surface px-3 pt-2.5">
            <div className="flex items-center justify-between text-[12px]">
              <span className="text-fg">{s.name}</span><span className="num text-muted">{s.unit} · normal {s.normal_min}–{s.normal_max}</span>
            </div>
            <SensorChart
              testId={`workspace-chart-${s.key}`}
              compact
              height={150}
              group={`case-${d.case.id}`}
              timestamps={series.timestamps}
              channels={[{ key: s.key, name: s.name, unit: s.unit, values: ch.values, band: [s.normal_min, s.normal_max], color: CHART_SERIES_COLORS[i % 4] }]}
              intervals={computed
                ? computed.intervals.filter((a) => a.label === "shutdown" || a.affected_sensors?.includes(s.key))
                : d.anomalies.filter((a) => a.sensor_key === s.key && a.label === "abnormal")}
              markers={markers}
            />
          </div>
        );
      })}
    </div>
  );
}

function Analysis({ d, run }: { d: CaseDetail; run?: DetectionRunDetail }) {
  const [source, setSource] = useState<"seeded" | "computed">(run ? "computed" : "seeded");
  const computed = source === "computed" ? run : undefined;
  const selected = useUI((s) => s.selectedHypothesisId);
  const select = useUI((s) => s.selectHypothesis);
  const ts = d.case.timeline.map((e) => e.at).concat(d.anomalies.flatMap((a) => [a.start, a.end])).sort();
  const lanes = computed
    ? [{ key: "__fault", name: "Fault candidates" }, { key: "__shutdown", name: "Shutdown (not fault)" }]
    : d.asset.sensors.filter((s) => d.anomalies.some((a) => a.sensor_key === s.key)).map((s) => ({ key: s.key, name: s.name }));
  const trackAnoms = computed
    ? computed.intervals.map((a) => ({ ...a, sensor_key: a.label === "shutdown" ? "__shutdown" : "__fault" }))
    : d.anomalies;
  const trackStart = d.anomalies.length ? d.anomalies.map((a) => a.start).sort()[0] : ts[0];
  const trackEnd = ts[ts.length - 1];
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3" data-testid="interval-source-toggle">
        <span className="text-[12px] text-muted">
          {computed ? <>Computed intervals from <span className="num text-fg2">{computed.run.id}</span> · red = pre-trip fault candidate, grey = post-trip shutdown (not a fault) · UTC</> : "Seeded interval labels (SYNTHETIC) · UTC"}
        </span>
        <div className="flex rounded-md border border-line bg-surface p-1">
          {(["seeded", "computed"] as const).map((s) => (
            <button key={s} disabled={s === "computed" && !run} onClick={() => setSource(s)} data-testid={`interval-source-${s}`}
              className={cn("relative rounded-[5px] px-2.5 py-1 text-[12px] transition-colors disabled:opacity-40", source === s ? "text-fg" : "text-muted hover:text-fg2")}>
              {source === s && <motion.span layoutId="interval-source" className="absolute inset-0 rounded-[5px] bg-elevated" />}
              <span className="relative">{s === "seeded" ? "Seeded labels" : "Computed"}</span>
            </button>
          ))}
        </div>
      </div>
      <Signals d={d} computed={computed} />
      <section>
        <div className="mb-3 flex items-center justify-between"><h3 className="text-[14px] font-medium text-fg">Anomaly timeline</h3><span className="font-mono text-[10px] text-muted">{computed ? "COMPUTED · " + computed.run.detector.toUpperCase() : "SEEDED INTERVAL LABELS"}</span></div>
        {lanes.length && trackStart && trackEnd ? (
          <div className="rounded-md border border-line-soft bg-card p-4">
            <InvestigationTimeline variant="track" start={trackStart} end={trackEnd} lanes={lanes} anomalies={trackAnoms} events={d.case.timeline} />
          </div>
        ) : <EmptyState title="No anomaly intervals labelled" description="Run detection in the Detection tab to compute intervals." />}
      </section>
      <section>
        <div className="mb-3 flex items-center justify-between gap-2">
          <h3 className="text-[14px] font-medium text-fg">Candidate causes</h3>
          <span className="text-[11.5px] text-muted">Seeded priors (hand-set). Computed evidence-based ranking is in the Root cause tab.</span>
        </div>
        {d.hypotheses.length ? (
          <motion.div variants={stagger(0.06)} initial="hidden" animate="show" className="grid gap-3 2xl:grid-cols-2" data-testid="hypothesis-list">
            {d.hypotheses.map((h, i) => <HypothesisCard key={h.id} hypothesis={h} rank={i + 1} selected={selected === h.id} onSelect={select} />)}
          </motion.div>
        ) : <EmptyState title="No candidate causes yet" description="This case shell has no seeded hypotheses. CIRCUIT does not invent causes." />}
      </section>
    </div>
  );
}

function CenterPanel({ d }: { d: CaseDetail }) {
  const inspect = useUI((s) => s.inspectEvidence);
  const c = d.case;
  const [runId, setRunId] = useState<string | null>(null);
  const { data: runs } = useRuns({ case_id: c.id });
  const effective = runId ?? runs?.items[0]?.id ?? null;
  const { data: run } = useRun(effective);
  const names = Object.fromEntries(d.asset.sensors.map((s) => [s.key, s.name]));
  const units = Object.fromEntries(d.asset.sensors.map((s) => [s.key, s.unit]));
  return (
    <div className="p-6" data-testid="workspace-center-panel">
      <div className="flex flex-wrap items-center gap-2">
        <span className="num text-[12px] text-fg2" data-testid="workspace-case-id">{c.id}</span>
        <StatusBadge status={c.status} /><StatusBadge status={c.severity === "critical" ? "critical" : c.severity} />
        {c.synthetic && <OriginTag kind="synthetic" />}
      </div>
      <h1 className="mt-3 text-2xl font-semibold tracking-tight text-fg sm:text-[28px]" data-testid="page-title">{c.title}</h1>
      <p className="mt-2 max-w-3xl text-[14px] leading-relaxed text-fg2">{c.summary}</p>
      <dl className="mt-4 flex flex-wrap gap-x-8 gap-y-2 font-mono text-[11.5px]">
        <div><dt className="inline text-muted">opened </dt><dd className="inline text-fg">{fmtDateTime(c.opened_at)}</dd></div>
        <div><dt className="inline text-muted">trip </dt><dd className="inline text-fg">{fmtDateTime(c.downtime_start)}</dd></div>
        <div><dt className="inline text-muted">downtime </dt><dd className="inline text-fg">{c.downtime_hours ? `${fmtNum(c.downtime_hours)} h` : "—"}</dd></div>
        <div><dt className="inline text-muted">owner </dt><dd className="inline text-fg">{c.owner}</dd></div>
      </dl>
      <CaseSubNav caseId={c.id} className="mt-6" />
      <AnimatedTabs
        layoutId="workspace-tabs"
        className="mt-6"
        tabs={[
          { id: "analysis", label: "Analysis", content: <Analysis key={run?.run.id ?? "none"} d={d} run={run} /> },
          { id: "rca", label: "Root cause", count: d.hypotheses.length, content: <RcaPanel caseId={d.case.id} hasRun={!!runs?.items.length} /> },
          { id: "review", label: "AI review", content: <ReviewPanel d={d} /> },
          { id: "detection", label: "Detection", count: runs?.total, content: c.dataset_id ? (
            <div className="space-y-6" data-testid="workspace-detection">
              <DetectionControls datasetId={c.dataset_id} caseId={c.id} onComplete={(r) => setRunId(r.run.id)} />
              <RunResult runId={effective} names={names} units={units} />
              <div className="panel p-5"><h3 className="eyebrow mb-3">Runs for this case</h3><RunHistory caseId={c.id} selected={effective} onSelect={setRunId} /></div>
            </div>
          ) : <EmptyState title="No dataset linked to this case" description="Link a dataset to run detection." /> },
          { id: "map", label: "Evidence map", count: d.evidence.length, content: d.evidence.length ? (
            <div className="space-y-2">
              <p className="text-[12px] text-muted">Seeded links (curated, not inferred). Computed links are in Root cause → Connections. Green supports, red contradicts. Click an evidence node to inspect it.</p>
              <EvidenceGraph hypotheses={d.hypotheses} evidence={d.evidence} onInspect={inspect} />
            </div>
          ) : <EmptyState title="No evidence to map" /> },
          { id: "log", label: "Event log", count: c.timeline.length, content: <InvestigationTimeline variant="log" events={c.timeline} /> },
        ]}
      />
    </div>
  );
}

const POLS = ["all", "supports", "contradicts", "neutral"] as const;

function EvidencePanel({ d }: { d: CaseDetail }) {
  const [pol, setPol] = useState<(typeof POLS)[number]>("all");
  const selectedH = useUI((s) => s.selectedHypothesisId);
  const selectH = useUI((s) => s.selectHypothesis);
  const inspect = useUI((s) => s.inspectEvidence);
  const inspected = useUI((s) => s.inspectedEvidenceId);
  const hyp = d.hypotheses.find((h) => h.id === selectedH);
  const items = useMemo(() => d.evidence.filter((e) => pol === "all" || e.polarity === pol), [d.evidence, pol]);
  return (
    <div className="flex h-full flex-col" data-testid="workspace-evidence-panel">
      <div className="border-b border-line p-4">
        <div className="flex items-center justify-between"><h2 className="text-[14px] font-medium text-fg">Evidence inspector</h2><span className="num text-[11px] text-muted">{items.length}/{d.evidence.length}</span></div>
        <div className="mt-3 flex flex-wrap gap-1">
          {POLS.map((p) => (
            <button key={p} onClick={() => setPol(p)} data-testid={`evidence-filter-${p}`}
              className={cn("rounded-sm border px-2 py-1 font-mono text-[10.5px] uppercase tracking-[0.06em] transition-colors", pol === p ? "border-fg/50 bg-elevated text-fg" : "border-line text-muted hover:text-fg2")}>
              {p}
            </button>
          ))}
        </div>
        {hyp && (
          <div className="mt-3 flex items-center justify-between gap-2 rounded-md border border-line bg-surface px-2.5 py-2 text-[12px]">
            <span className="truncate text-fg2">Focus: <span className="text-fg">{hyp.title}</span></span>
            <button onClick={() => selectH(null)} className="shrink-0 text-muted hover:text-fg" data-testid="evidence-clear-focus">Clear</button>
          </div>
        )}
      </div>
      <div className="flex-1 overflow-y-auto p-4">
        {items.length ? (
          <motion.div key={pol} variants={stagger(0.04)} initial="hidden" animate="show" className="space-y-2.5">
            {items.map((e) => (
              <EvidenceCard key={e.evidence_id} item={e} selected={inspected === e.evidence_id} dimmed={!!selectedH && !e.hypothesis_ids.includes(selectedH)} onInspect={inspect} />
            ))}
          </motion.div>
        ) : <EmptyState title="No evidence" description="No evidence items are attached to this case yet." />}
      </div>
    </div>
  );
}

function Handle() {
  return <PanelResizeHandle className="group relative w-px bg-line transition-colors data-[resize-handle-state=drag]:bg-fg2 data-[resize-handle-state=hover]:bg-fg2/60"><span className="absolute inset-y-0 -left-1.5 -right-1.5" /></PanelResizeHandle>;
}

export default function InvestigationWorkspace() {
  const { id = "" } = useParams();
  const { data: d, isLoading, error, refetch } = useCaseDetail(id);
  const wide = useIsWide();
  const leftRef = useRef<ImperativePanelHandle>(null);
  const rightRef = useRef<ImperativePanelHandle>(null);
  const [leftCollapsed, setLeftCollapsed] = useState(false);
  const [rightCollapsed, setRightCollapsed] = useState(false);
  const inspected = useUI((s) => s.inspectedEvidenceId);
  const inspect = useUI((s) => s.inspectEvidence);
  const selectH = useUI((s) => s.selectHypothesis);

  useEffect(() => {
    selectH(null);
    inspect(null);
  }, [id, selectH, inspect]);

  if (isLoading) return <div className="p-8"><LoadingSkeleton /></div>;
  if (error || !d) return <div className="p-8"><ErrorState error={error} title="Investigation unavailable" onRetry={() => refetch()} /></div>;

  const drawer = <EvidenceDrawer item={d.evidence.find((e) => e.evidence_id === inspected) ?? null} hypotheses={d.hypotheses} onClose={() => inspect(null)} />;
  const toggle = (ref: React.RefObject<ImperativePanelHandle | null>) => { const p = ref.current; if (p) { p.isCollapsed() ? p.expand() : p.collapse(); } };

  if (!wide) {
    return (
      <div data-testid="investigation-workspace" className="divide-y divide-line">
        <CenterPanel key={d.case.id} d={d} />
        <div className="max-h-[80vh]"><EvidencePanel key={d.case.id} d={d} /></div>
        <LeftPanel d={d} />
        {drawer}
      </div>
    );
  }

  return (
    <div data-testid="investigation-workspace" className="relative h-[calc(100vh-56px)]">
      <div className="absolute bottom-3 left-3 z-10 flex gap-1">
        <button onClick={() => toggle(leftRef)} className="rounded-md border border-line bg-surface p-1.5 text-muted hover:text-fg" data-testid="workspace-toggle-left" aria-label="Toggle navigation panel">
          {leftCollapsed ? <PanelLeftOpen className="h-3.5 w-3.5" /> : <PanelLeftClose className="h-3.5 w-3.5" />}
        </button>
        <button onClick={() => toggle(rightRef)} className="rounded-md border border-line bg-surface p-1.5 text-muted hover:text-fg" data-testid="workspace-toggle-right" aria-label="Toggle evidence panel">
          {rightCollapsed ? <PanelRightOpen className="h-3.5 w-3.5" /> : <PanelRightClose className="h-3.5 w-3.5" />}
        </button>
      </div>
      <PanelGroup direction="horizontal" autoSaveId="circuit-workspace">
        <Panel ref={leftRef} defaultSize={18} minSize={14} maxSize={26} collapsible collapsedSize={0} onCollapse={() => setLeftCollapsed(true)} onExpand={() => setLeftCollapsed(false)} className="bg-surface">
          <div className="h-full overflow-y-auto"><LeftPanel d={d} /></div>
        </Panel>
        <Handle />
        <Panel defaultSize={56} minSize={40}>
          <div className="h-full overflow-y-auto"><CenterPanel key={d.case.id} d={d} /></div>
        </Panel>
        <Handle />
        <Panel ref={rightRef} defaultSize={26} minSize={20} maxSize={36} collapsible collapsedSize={0} onCollapse={() => setRightCollapsed(true)} onExpand={() => setRightCollapsed(false)} className="bg-surface">
          <EvidencePanel key={d.case.id} d={d} />
        </Panel>
      </PanelGroup>
      {drawer}
    </div>
  );
}
