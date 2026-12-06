import { motion } from "framer-motion";
import { AlertOctagon, Activity, ClipboardList, FolderOpen, MessageSquareText, Search, Wrench, type LucideIcon } from "lucide-react";
import type { AnomalyInterval, TimelineEvent } from "@/lib/types";
import { cn, fmtDateTime } from "@/lib/utils";
import { fadeUp, stagger } from "@/lib/motion";

const EVENT_ICON: Record<TimelineEvent["kind"], LucideIcon> = {
  anomaly: Activity, maintenance: Wrench, alarm: AlertOctagon, trip: AlertOctagon, case: FolderOpen, inspection: Search, operator: MessageSquareText,
};
const EVENT_TONE: Record<TimelineEvent["kind"], string> = {
  anomaly: "text-amber", maintenance: "text-fg2", alarm: "text-crit", trip: "text-crit", case: "text-info", inspection: "text-fg2", operator: "text-fg2",
};

interface TrackProps {
  variant: "track";
  start: string;
  end: string;
  lanes: { key: string; name: string }[];
  anomalies: AnomalyInterval[];
  events: TimelineEvent[];
}
interface LogProps { variant: "log"; events: TimelineEvent[]; onSelect?: (e: TimelineEvent) => void }

export function InvestigationTimeline(props: TrackProps | LogProps) {
  return props.variant === "track" ? <Track {...props} /> : <Log {...props} />;
}

function Track({ start, end, lanes, anomalies, events }: TrackProps) {
  const t0 = new Date(start).getTime();
  const span = new Date(end).getTime() - t0;
  const pos = (iso: string) => Math.min(100, Math.max(0, ((new Date(iso).getTime() - t0) / span) * 100));
  const ticks = Array.from({ length: 7 }, (_, i) => new Date(t0 + (span * i) / 6).toISOString());
  const inRange = events.filter((e) => { const p = (new Date(e.at).getTime() - t0) / span; return p >= 0 && p <= 1; });
  return (
    <div data-testid="anomaly-timeline-track" className="space-y-2">
      {lanes.map((lane, li) => (
        <div key={lane.key} className="grid grid-cols-[150px_1fr] items-center gap-3">
          <span className="truncate text-[12px] text-fg2">{lane.name}</span>
          <div className="relative h-6 rounded-sm bg-surface">
            {anomalies.filter((a) => a.sensor_key === lane.key).map((a) => (
              <motion.div
                key={a.id}
                title={`${a.id} · ${fmtDateTime(a.start)} → ${fmtDateTime(a.end)} · ${a.description}`}
                initial={{ scaleX: 0 }}
                animate={{ scaleX: 1 }}
                transition={{ duration: 0.6, delay: 0.08 * li, ease: [0.22, 1, 0.36, 1] }}
                style={{ left: `${pos(a.start)}%`, width: `${pos(a.end) - pos(a.start)}%`, transformOrigin: "left" }}
                className={cn("absolute inset-y-1 rounded-[3px] border",
                  a.label === "normal" ? "border-ok/30 bg-ok/10" : a.label === "shutdown" ? "border-line bg-muted/25" : a.severity === "high" ? "border-crit/50 bg-crit/25" : "border-amber/50 bg-amber/20")}
              />
            ))}
          </div>
        </div>
      ))}
      <div className="grid grid-cols-[150px_1fr] items-center gap-3">
        <span className="text-[12px] text-fg2">Events</span>
        <div className="relative h-6 rounded-sm bg-surface">
          {inRange.map((e, i) => (
            <span
              key={`${e.at}-${i}`}
              title={`${fmtDateTime(e.at)} · ${e.label}`}
              style={{ left: `${pos(e.at)}%` }}
              className={cn("absolute top-1/2 h-3 w-[3px] -translate-x-1/2 -translate-y-1/2 rounded-full", e.kind === "trip" ? "bg-crit" : e.kind === "anomaly" ? "bg-amber" : "bg-fg2")}
            />
          ))}
        </div>
      </div>
      <div className="grid grid-cols-[150px_1fr] gap-3">
        <span className="font-mono text-[9px] text-muted">UTC</span>
        <div className="relative h-4">
          {ticks.map((t, i) => (
            <span key={t} style={{ left: `${(i / 6) * 100}%` }} className={cn("num absolute text-[10px] text-muted", i === 0 ? "" : i === 6 ? "-translate-x-full" : "-translate-x-1/2")}>
              {fmtDateTime(t).replace(" UTC", "")}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

function Log({ events, onSelect }: LogProps) {
  const sorted = [...events].sort((a, b) => a.at.localeCompare(b.at));
  return (
    <motion.ol variants={stagger(0.04)} initial="hidden" animate="show" data-testid="investigation-event-log" className="relative space-y-0">
      <span className="absolute bottom-3 left-[15px] top-3 w-px bg-line" aria-hidden />
      {sorted.map((e, i) => {
        const Icon = EVENT_ICON[e.kind] ?? ClipboardList;
        return (
          <motion.li variants={fadeUp} key={`${e.at}-${i}`}>
            <button type="button" onClick={() => onSelect?.(e)} className="group relative flex w-full items-start gap-4 rounded-md py-2.5 pr-2 text-left hover:bg-card">
              <span className={cn("relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-line bg-surface", EVENT_TONE[e.kind])}>
                <Icon className="h-3.5 w-3.5" />
              </span>
              <span className="min-w-0 pt-1">
                <span className="block text-[13.5px] text-fg">{e.label}</span>
                <span className="num mt-0.5 block text-[11px] text-muted">{fmtDateTime(e.at)}{e.ref_id ? ` · ${e.ref_id}` : ""}</span>
              </span>
            </button>
          </motion.li>
        );
      })}
    </motion.ol>
  );
}
