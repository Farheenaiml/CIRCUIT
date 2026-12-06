import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

export const DEFAULT_WEIGHTS = { temporal: 0.2, sensor: 0.3, maintenance: 0.2, rules: 0.3 };
export const DEFAULT_PENALTY = 0.6;
export type Weights = typeof DEFAULT_WEIGHTS;

const LABELS: Record<keyof Weights, string> = {
  temporal: "Temporal relevance", sensor: "Anomaly / sensor relevance", maintenance: "Maintenance similarity", rules: "Engineering rules",
};

function Slider({ id, label, value, hint, onChange }: { id: string; label: string; value: number; hint?: string; onChange: (v: number) => void }) {
  return (
    <label className="block" htmlFor={id}>
      <div className="mb-1 flex items-center justify-between text-[12px]">
        <span className="text-fg2">{label}</span>
        <span className="num text-fg">{value.toFixed(2)}{hint && <span className="text-muted"> → {hint}</span>}</span>
      </div>
      <input id={id} type="range" min={0} max={1} step={0.05} value={value} onChange={(e) => onChange(Number(e.target.value))}
        data-testid={id} className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-elevated accent-white" />
    </label>
  );
}

export function WeightControls({ weights, penalty, normalized, onWeights, onPenalty }: {
  weights: Weights; penalty: number; normalized?: Record<string, number>;
  onWeights: (w: Weights) => void; onPenalty: (p: number) => void;
}) {
  const changed = JSON.stringify(weights) !== JSON.stringify(DEFAULT_WEIGHTS) || penalty !== DEFAULT_PENALTY;
  return (
    <section className="panel space-y-4 p-5" data-testid="cf-weights">
      <div className="flex items-center justify-between">
        <h3 className="eyebrow">Scoring weights</h3>
        <Button size="sm" variant="ghost" disabled={!changed} onClick={() => { onWeights(DEFAULT_WEIGHTS); onPenalty(DEFAULT_PENALTY); }} data-testid="cf-weights-reset"><RotateCcw />Defaults</Button>
      </div>
      {(Object.keys(LABELS) as (keyof Weights)[]).map((k) => (
        <Slider key={k} id={`cf-weight-${k}`} label={LABELS[k]} value={weights[k]} hint={normalized ? normalized[k]?.toFixed(2) : undefined}
          onChange={(v) => onWeights({ ...weights, [k]: v })} />
      ))}
      <Slider id="cf-penalty" label="Contradiction penalty weight" value={penalty} onChange={onPenalty} />
      <p className="text-[11px] leading-relaxed text-muted">Weights are normalised to sum to 1 (→ value). Same Phase 3 engine: final = Σ wᵢ·componentᵢ × (1 − penalty·C).</p>
    </section>
  );
}
