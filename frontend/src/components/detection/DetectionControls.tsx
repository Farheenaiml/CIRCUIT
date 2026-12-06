import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Cpu, Play } from "lucide-react";
import { useRunDetection } from "@/lib/queries";
import type { DetectionRunDetail, DetectorName } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

const DETECTORS: { id: DetectorName; label: string; hint: string; thrLabel: string; thrDefault: string }[] = [
  { id: "robust_z", label: "Robust Z-score", hint: "Median / MAD per sensor, fitted on the baseline window. Flags rows where any sensor's |z| exceeds the threshold.", thrLabel: "|z| threshold", thrDefault: "3.5" },
  { id: "isolation_forest", label: "Isolation Forest", hint: "scikit-learn Isolation Forest (200 trees, seed 42) trained only on baseline rows; flags scores above a baseline quantile.", thrLabel: "Baseline quantile", thrDefault: "0.99" },
];

export function DetectionControls({ datasetId, version, caseId, onComplete }: {
  datasetId: string; version?: number; caseId?: string; onComplete: (d: DetectionRunDetail) => void;
}) {
  const [detector, setDetector] = useState<DetectorName>("robust_z");
  const [threshold, setThreshold] = useState("");
  const [baseline, setBaseline] = useState(0.4);
  const [smoothing, setSmoothing] = useState(3);
  const run = useRunDetection();
  const meta = DETECTORS.find((d) => d.id === detector)!;

  const submit = () => {
    const thr = threshold ? Number(threshold) : undefined;
    run.mutate(
      { dataset_id: datasetId, version, detector, threshold: thr, baseline_fraction: baseline, smoothing_window: smoothing, case_id: caseId },
      { onSuccess: onComplete },
    );
  };

  return (
    <div className="panel relative overflow-hidden p-5" data-testid="detection-controls">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 className="flex items-center gap-2 text-[14px] font-medium text-fg"><Cpu className="h-4 w-4 text-fg2" /> Run analysis</h3>
          <p className="mt-1 max-w-xl text-[12.5px] leading-relaxed text-muted">{meta.hint}</p>
        </div>
        <div role="radiogroup" aria-label="Detector" className="flex rounded-md border border-line bg-surface p-1">
          {DETECTORS.map((d) => (
            <button key={d.id} role="radio" aria-checked={detector === d.id} onClick={() => { setDetector(d.id); setThreshold(""); }}
              data-testid={`detector-option-${d.id}`}
              className={cn("relative rounded-[5px] px-3 py-1.5 text-[12.5px] transition-colors", detector === d.id ? "text-fg" : "text-muted hover:text-fg2")}>
              {detector === d.id && <motion.span layoutId={`detector-pill-${datasetId}`} className="absolute inset-0 rounded-[5px] bg-elevated" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
              <span className="relative">{d.label}</span>
            </button>
          ))}
        </div>
      </div>
      <div className="mt-5 grid gap-4 sm:grid-cols-3">
        <label className="block">
          <span className="mb-1.5 block text-[12px] text-fg2">{meta.thrLabel}</span>
          <input value={threshold} onChange={(e) => setThreshold(e.target.value)} inputMode="decimal" placeholder={`default ${meta.thrDefault}`} data-testid="detection-threshold-input"
            className="num h-9 w-full rounded-md border border-line bg-surface px-3 text-[13px] text-fg outline-none placeholder:text-muted focus:border-fg2/60" />
        </label>
        <label className="block">
          <span className="mb-1.5 flex justify-between text-[12px] text-fg2">Baseline window <span className="num text-fg">{Math.round(baseline * 100)}%</span></span>
          <input type="range" min={0.1} max={0.8} step={0.05} value={baseline} onChange={(e) => setBaseline(Number(e.target.value))} data-testid="detection-baseline-slider" className="mt-2 w-full accent-[#F5F5F4]" />
          <span className="mt-1 block text-[11px] text-muted">earliest operating rows before the trip</span>
        </label>
        <label className="block">
          <span className="mb-1.5 flex justify-between text-[12px] text-fg2">Rolling median <span className="num text-fg">{smoothing} pt</span></span>
          <input type="range" min={1} max={15} step={2} value={smoothing} onChange={(e) => setSmoothing(Number(e.target.value))} data-testid="detection-smoothing-slider" className="mt-2 w-full accent-[#F5F5F4]" />
          <span className="mt-1 block text-[11px] text-muted">1 = no smoothing</span>
        </label>
      </div>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
        <AnimatePresence mode="wait">
          {run.error ? (
            <motion.p key="err" initial={{ opacity: 0 }} animate={{ opacity: 1 }} role="alert" data-testid="detection-error" className="text-[12.5px] text-crit">{run.error.message}</motion.p>
          ) : <motion.span key="none" />}
        </AnimatePresence>
        <Button variant="primary" onClick={submit} disabled={run.isPending} data-testid="run-analysis-button"><Play /> {run.isPending ? "Analysing…" : "Run analysis"}</Button>
      </div>
      {run.isPending && (
        <div className="absolute inset-x-0 bottom-0 h-0.5 overflow-hidden bg-elevated" data-testid="detection-progress">
          <div className="h-full w-1/3 animate-scan bg-fg" />
        </div>
      )}
    </div>
  );
}
