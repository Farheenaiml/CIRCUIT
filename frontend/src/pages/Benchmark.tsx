import { useState } from "react";
import { Play } from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { ErrorState } from "@/components/common/ErrorState";
import { Button } from "@/components/ui/button";
import { useRunBenchmark } from "@/lib/queries";
import type { FaultType } from "@/lib/types";
import { fmtDateTime } from "@/lib/utils";

const FAULTS: { value: FaultType; label: string }[] = [
  { value: "bearing_wear", label: "Bearing wear" },
  { value: "lubricant_degradation", label: "Lubricant degradation" },
  { value: "sensor_drift", label: "Sensor drift" },
  { value: "filter_fouling", label: "Filter fouling" },
];

function isFaultType(value: string): value is FaultType {
  return FAULTS.some((fault) => fault.value === value);
}

export default function Benchmark() {
  const [faultType, setFaultType] = useState<FaultType>("bearing_wear");
  const run = useRunBenchmark();
  return (
    <div>
      <PageHeader eyebrow="Fault Injection Lab" title="Benchmark" description="Measure CIRCUIT against faults whose cause is known in advance." />
      <div className="space-y-6">
        <section className="panel p-6" data-testid="fault-injection-controls">
          <div className="mb-4">
            <h3 className="eyebrow">Run a synthetic scenario</h3>
            <p className="mt-2 text-[12.5px] leading-relaxed text-muted">
              A reproducible in-memory compressor signal is evaluated by the production Robust Z-score and Isolation Forest detectors. Stored datasets are not changed.
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-4">
            <label className="block min-w-56">
              <span className="mb-1.5 block text-[12.5px] text-fg2">Injected fault</span>
              <select value={faultType} onChange={(event) => {
                if (isFaultType(event.currentTarget.value)) setFaultType(event.currentTarget.value);
              }} data-testid="fault-injection-type"
                className="h-9 w-full rounded-md border border-line bg-surface px-2.5 text-[13px] text-fg outline-none focus:border-fg2/60">
                {FAULTS.map((fault) => <option key={fault.value} value={fault.value}>{fault.label}</option>)}
              </select>
            </label>
            <Button size="sm" variant="primary" disabled={run.isPending}
              onClick={() => run.mutate({ fault_type: faultType, seed: 2026 })}
              data-testid="fault-injection-run">
              <Play />{run.isPending ? "Running…" : "Run fault injection"}
            </Button>
          </div>
          {run.error && <div className="mt-4"><ErrorState error={run.error} title="Fault injection failed" /></div>}
        </section>

        {run.data && (
          <section className="panel p-6" data-testid="fault-injection-results">
            <div className="mb-4">
              <h3 className="eyebrow">{run.data.fault_label} · {run.data.scenario_id}</h3>
              <p className="mt-2 text-[12.5px] leading-relaxed text-muted">
                {run.data.row_count} synthetic rows · fault at {fmtDateTime(run.data.injected_at)} · trip at {fmtDateTime(run.data.trip_at)} · seed {run.data.seed}
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-left text-[12px]">
                <thead className="border-b border-line text-muted">
                  <tr>{["Detector", "Precision", "Recall", "F1", "Detection delay", "Flagged points"].map((heading) => <th key={heading} className="pb-2 pr-3 font-medium">{heading}</th>)}</tr>
                </thead>
                <tbody className="divide-y divide-line-soft">
                  {run.data.results.map((result) => (
                    <tr key={result.detector} data-testid={`fault-injection-result-${result.detector}`}>
                      <td className="py-2.5 pr-3 font-mono text-fg">{result.detector}</td>
                      <td className="num py-2.5 pr-3">{result.precision.toFixed(3)}</td>
                      <td className="num py-2.5 pr-3">{result.recall.toFixed(3)}</td>
                      <td className="num py-2.5 pr-3">{result.f1.toFixed(3)}</td>
                      <td className="num py-2.5 pr-3">{result.detection_delay_minutes === null ? "Not detected" : `${result.detection_delay_minutes} min`}</td>
                      <td className="num py-2.5 pr-3">{result.detected_fault_points}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-4 text-[11.5px] leading-relaxed text-muted">{run.data.disclaimer}</p>
          </section>
        )}
      </div>
    </div>
  );
}
