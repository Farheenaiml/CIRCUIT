import { cn } from "@/lib/utils";

type Tone = "ok" | "amber" | "crit" | "info" | "muted";

const TONES: Record<Tone, string> = {
  ok: "text-ok bg-ok-bg border-ok/25",
  amber: "text-amber bg-amber-bg border-amber/25",
  crit: "text-crit bg-crit-bg border-crit/30",
  info: "text-info bg-info-bg border-info/25",
  muted: "text-fg2 bg-surface border-line",
};
const DOT: Record<Tone, string> = { ok: "bg-ok", amber: "bg-amber", crit: "bg-crit", info: "bg-info", muted: "bg-muted" };

const MAP: Record<string, [Tone, string]> = {
  operational: ["ok", "Operational"],
  attention: ["amber", "Attention"],
  critical: ["crit", "Critical"],
  offline: ["muted", "Offline"],
  open: ["amber", "Open"],
  in_review: ["info", "In review"],
  closed: ["muted", "Closed"],
  draft: ["muted", "Draft"],
  high: ["crit", "High"],
  medium: ["amber", "Medium"],
  low: ["muted", "Low"],
  supports: ["ok", "Supports"],
  contradicts: ["crit", "Contradicts"],
  neutral: ["muted", "Neutral"],
  pass: ["ok", "Pass"],
  warn: ["amber", "Warn"],
  fail: ["crit", "Fail"],
  implemented: ["ok", "Implemented"],
  partial: ["amber", "Partial"],
  planned: ["muted", "Planned"],
  abnormal: ["crit", "Abnormal"],
  normal: ["ok", "Normal"],
};

export function StatusBadge({ status, label, className, testId }: { status: string; label?: string; className?: string; testId?: string }) {
  const [tone, text] = MAP[status] ?? (["muted", status] as [Tone, string]);
  return (
    <span
      data-testid={testId ?? `status-badge-${status}`}
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 font-mono text-[10.5px] font-medium uppercase tracking-[0.08em]",
        TONES[tone],
        className,
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", DOT[tone])} aria-hidden />
      {label ?? text}
    </span>
  );
}
