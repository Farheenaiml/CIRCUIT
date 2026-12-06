import type { Citation } from "@/lib/types";
import { cn } from "@/lib/utils";

const POL = {
  supports: "border-ok/40 text-ok hover:bg-ok-bg",
  contradicts: "border-crit/45 text-crit hover:bg-crit-bg",
  related: "border-line text-fg2 hover:bg-elevated",
};

export const isSeededBasis = (b: Citation["basis"]) => b === "seeded_link" || b === "seeded_label";

export function CitationChip({ c, onOpen, testId }: { c: Citation; onOpen: (c: Citation) => void; testId: string }) {
  return (
    <button type="button" onClick={() => onOpen(c)} title={c.reason} data-testid={testId}
      className={cn("group inline-flex items-center gap-1.5 rounded-sm border px-1.5 py-[3px] text-left transition-colors duration-150", POL[c.polarity])}>
      <span className="num text-[11px]">{c.ref_id}</span>
      {c.locator && <span className="num text-[10.5px] text-muted">· {c.locator}</span>}
      <span className={cn("font-mono text-[8.5px] tracking-[0.1em]", isSeededBasis(c.basis) ? "text-muted" : "text-fg2")}>
        {isSeededBasis(c.basis) ? "SEEDED" : "COMPUTED"}
      </span>
    </button>
  );
}

export function CitationGroup({ title, items, hypId, onOpen }: { title: string; items: Citation[]; hypId: string; onOpen: (c: Citation) => void }) {
  if (!items.length) return null;
  return (
    <div>
      <h5 className="eyebrow mb-1.5">{title} <span className="num text-muted">({items.length})</span></h5>
      <div className="flex flex-wrap gap-1.5">
        {items.map((c, i) => <CitationChip key={`${c.ref_id}-${c.locator}-${i}`} c={c} onOpen={onOpen} testId={`citation-${hypId}-${c.polarity}-${i}`} />)}
      </div>
    </div>
  );
}
