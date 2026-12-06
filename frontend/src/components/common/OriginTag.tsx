import { cn } from "@/lib/utils";

const KIND = {
  synthetic: { label: "SYNTHETIC", cls: "border-amber/40 text-amber", title: "Generated demonstration data with a fixed seed" },
  demo: { label: "DEMO", cls: "border-amber/40 text-amber", title: "Value derived from seeded demonstration records" },
  prior: { label: "SEEDED PRIOR", cls: "border-line text-fg2", title: "Hand-set seeded value — not produced by a model" },
  computed: { label: "COMPUTED", cls: "border-ok/40 text-ok", title: "Calculated by CIRCUIT from stored data" },
  uploaded: { label: "UPLOADED", cls: "border-info/40 text-info", title: "Data uploaded by a user" },
  synthetic_input: { label: "SYNTHETIC INPUT / COMPUTED ANALYSIS", cls: "border-amber/40 text-amber", title: "Computed by CIRCUIT from seeded synthetic data" },
  seeded: { label: "SEEDED", cls: "border-line text-fg2", title: "Hand-curated seeded record or link, not inferred" },
} as const;

export type OriginKind = keyof typeof KIND;

export function OriginTag({ kind, className }: { kind: OriginKind; className?: string }) {
  const k = KIND[kind];
  return (
    <span
      title={k.title}
      data-testid={`origin-tag-${kind}`}
      className={cn("inline-flex items-center rounded-sm border px-1.5 py-[1px] font-mono text-[9.5px] font-semibold tracking-[0.12em]", k.cls, className)}
    >
      {k.label}
    </span>
  );
}

export const originKindFor = (origin: string): OriginKind =>
  origin === "uploaded" ? "uploaded" : origin === "computed" ? "computed" : "synthetic";
