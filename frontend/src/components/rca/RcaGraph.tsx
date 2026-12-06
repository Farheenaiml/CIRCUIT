import { useMemo } from "react";
import { Background, Controls, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { Citation, RankedHypothesis } from "@/lib/types";
import { COLORS } from "@/lib/utils";
import { isSeededBasis } from "./CitationChip";

const POL = { supports: COLORS.ok, contradicts: COLORS.crit, related: COLORS.muted };

const style = (border: string, bold = false) => ({
  background: COLORS.card, color: COLORS.fg, border: `1px solid ${border}`, borderRadius: 6, fontSize: 11.5,
  padding: "8px 10px", width: 220, textAlign: "left" as const, fontWeight: bold ? 600 : 400,
});

export function RcaGraph({ hypotheses, onOpen }: { hypotheses: RankedHypothesis[]; onOpen: (c: Citation) => void }) {
  const { nodes, edges, byId } = useMemo(() => {
    const refs = new Map<string, Citation>();
    hypotheses.forEach((h) => h.citations.filter((c) => c.polarity !== "related").forEach((c) => { if (!refs.has(c.ref_id)) refs.set(c.ref_id, c); }));
    const list = [...refs.values()];
    const offset = Math.max(0, (list.length * 54 - hypotheses.length * 110) / 2);
    const nodes: Node[] = [
      ...hypotheses.map((h, i) => ({ id: `H:${h.hypothesis_id}`, position: { x: 0, y: offset + i * 110 }, data: { label: `#${h.rank} · ${h.title} · ${h.score.toFixed(2)}` },
        style: style(COLORS.fg2, true), sourcePosition: "right", targetPosition: "left" }) as Node),
      ...list.map((c, i) => ({ id: `R:${c.ref_id}`, position: { x: 420, y: i * 54 }, data: { label: `${c.ref_id} · ${c.kind?.replace("_", " ") ?? c.ref_type}` },
        style: style(COLORS.line), sourcePosition: "right", targetPosition: "left" }) as Node),
    ];
    const seen = new Set<string>();
    const edges: Edge[] = hypotheses.flatMap((h) => h.citations.filter((c) => c.polarity !== "related").flatMap((c) => {
      const id = `${h.hypothesis_id}-${c.ref_id}-${c.polarity}`;
      if (seen.has(id)) return [];
      seen.add(id);
      return [{ id, source: `H:${h.hypothesis_id}`, target: `R:${c.ref_id}`,
        style: { stroke: POL[c.polarity], strokeWidth: 1.3, strokeDasharray: isSeededBasis(c.basis) ? "4 4" : undefined, opacity: 0.8 } }];
    }));
    return { nodes, edges, byId: refs };
  }, [hypotheses]);

  return (
    <div data-testid="rca-graph" className="h-[520px] overflow-hidden rounded-lg border border-line bg-surface">
      <ReactFlow nodes={nodes} edges={edges} fitView nodesConnectable={false} proOptions={{ hideAttribution: true }} style={{ background: COLORS.surface }}
        onNodeClick={(_, n) => { const c = byId.get(n.id.slice(2)); if (n.id.startsWith("R:") && c) onOpen(c); }}>
        <Background color="#26262a" gap={24} size={1} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
