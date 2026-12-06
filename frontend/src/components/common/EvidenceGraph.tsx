import { useMemo } from "react";
import { Background, Controls, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { EvidenceItem, Hypothesis } from "@/lib/types";
import { COLORS } from "@/lib/utils";

const POL = { supports: COLORS.ok, contradicts: COLORS.crit, neutral: COLORS.muted };

const nodeStyle = (border: string) => ({
  background: COLORS.card, color: COLORS.fg, border: `1px solid ${border}`, borderRadius: 6,
  fontSize: 11.5, fontFamily: "Geist, Inter, sans-serif", padding: "8px 10px", width: 230, textAlign: "left" as const,
});

export function EvidenceGraph({ hypotheses, evidence, onInspect }: {
  hypotheses: Hypothesis[]; evidence: EvidenceItem[]; onInspect: (id: string) => void;
}) {
  const { nodes, edges } = useMemo(() => {
    const rowH = 64;
    const hOffset = Math.max(0, ((evidence.length - hypotheses.length) * rowH) / 2 - 40);
    const nodes: Node[] = [
      ...hypotheses.map((h, i) => ({
        id: h.id, position: { x: 0, y: hOffset + i * 110 }, data: { label: `${h.id.slice(-1)} · ${h.title}` },
        style: { ...nodeStyle(COLORS.fg2), fontWeight: 600 }, sourcePosition: "right", targetPosition: "left",
      }) as Node),
      ...evidence.map((e, i) => ({
        id: e.evidence_id, position: { x: 420, y: i * rowH }, data: { label: `${e.evidence_id} · ${e.title}` },
        style: nodeStyle(POL[e.polarity]), targetPosition: "left", sourcePosition: "right",
      }) as Node),
    ];
    const edges: Edge[] = evidence.flatMap((e) => e.hypothesis_ids.map((hid) => ({
      id: `${hid}-${e.evidence_id}`, source: hid, target: e.evidence_id,
      style: { stroke: POL[e.polarity], strokeWidth: 1.2, opacity: e.polarity === "neutral" ? 0.35 : 0.75 },
      animated: false,
    })));
    return { nodes, edges };
  }, [hypotheses, evidence]);

  return (
    <div data-testid="evidence-graph" className="h-[520px] overflow-hidden rounded-lg border border-line bg-surface">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        nodesConnectable={false}
        nodesDraggable
        onNodeClick={(_, n) => { if (n.id.startsWith("EV-")) onInspect(n.id); }}
        proOptions={{ hideAttribution: true }}
        style={{ background: COLORS.surface }}
      >
        <Background color="#26262a" gap={24} size={1} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
