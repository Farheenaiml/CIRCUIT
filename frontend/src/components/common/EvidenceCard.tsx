import { motion } from "framer-motion";
import { Activity, AlertOctagon, BookText, ClipboardList, MessageSquareText, Search, type LucideIcon } from "lucide-react";
import type { EvidenceItem, EvidenceKind } from "@/lib/types";
import { cn, fmtDateTime } from "@/lib/utils";
import { fadeUp } from "@/lib/motion";
import { StatusBadge } from "./StatusBadge";

export const KIND_META: Record<EvidenceKind, { icon: LucideIcon; label: string }> = {
  sensor_anomaly: { icon: Activity, label: "Sensor" },
  maintenance_record: { icon: ClipboardList, label: "Maintenance" },
  alarm_event: { icon: AlertOctagon, label: "Alarm" },
  operator_log: { icon: MessageSquareText, label: "Operator log" },
  inspection_finding: { icon: Search, label: "Inspection" },
  spec_reference: { icon: BookText, label: "Specification" },
};

const BAR = { supports: "bg-ok", contradicts: "bg-crit", neutral: "bg-muted" };

export function ContributionBar({ value }: { value: number }) {
  const pct = Math.min(100, Math.abs(value) * 100);
  return (
    <div className="relative h-1 w-full rounded-full bg-elevated" aria-label={`Seeded contribution ${value.toFixed(2)}`}>
      <div className="absolute left-1/2 top-[-2px] h-2 w-px bg-line" />
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${pct / 2}%` }}
        transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
        className={cn("absolute top-0 h-1 rounded-full", value >= 0 ? "left-1/2 bg-ok" : "right-1/2 bg-crit")}
      />
    </div>
  );
}

export function EvidenceCard({ item, selected, dimmed, onInspect }: {
  item: EvidenceItem; selected?: boolean; dimmed?: boolean; onInspect: (id: string) => void;
}) {
  const meta = KIND_META[item.kind];
  const Icon = meta.icon;
  return (
    <motion.button
      variants={fadeUp}
      layout
      type="button"
      onClick={() => onInspect(item.evidence_id)}
      data-testid={`evidence-card-${item.evidence_id}`}
      className={cn(
        "group relative w-full overflow-hidden rounded-md border bg-card p-3.5 pl-4 text-left transition-[background-color,border-color,opacity] duration-200 hover:bg-elevated",
        selected ? "border-fg/60" : "border-line",
        dimmed && "opacity-40 hover:opacity-100",
      )}
    >
      <span className={cn("absolute inset-y-0 left-0 w-[3px]", BAR[item.polarity])} aria-hidden />
      <div className="flex items-center justify-between gap-2">
        <span className="num text-[11px] text-fg2">{item.evidence_id}</span>
        <StatusBadge status={item.polarity} />
      </div>
      <div className="mt-2 flex items-start gap-2">
        <Icon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted" />
        <h4 className="text-[13.5px] font-medium leading-snug text-fg">{item.title}</h4>
      </div>
      <p className="mt-1.5 line-clamp-2 text-[12.5px] leading-relaxed text-muted">{item.summary}</p>
      <div className="mt-3 space-y-1.5">
        <ContributionBar value={item.contribution} />
        <div className="flex items-center justify-between font-mono text-[10.5px] text-muted">
          <span>{meta.label} · {fmtDateTime(item.observed_start ?? item.recorded_at)}</span>
          <span title="Seeded prior, not computed">{item.contribution >= 0 ? "+" : ""}{item.contribution.toFixed(2)}</span>
        </div>
      </div>
    </motion.button>
  );
}
