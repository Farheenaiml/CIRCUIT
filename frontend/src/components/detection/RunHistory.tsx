import { motion } from "framer-motion";
import { useRuns } from "@/lib/queries";
import { fadeUp, stagger } from "@/lib/motion";
import { cn, fmtDateTime } from "@/lib/utils";

export function RunHistory({ datasetId, caseId, selected, onSelect }: {
  datasetId?: string; caseId?: string; selected: string | null; onSelect: (id: string) => void;
}) {
  const { data } = useRuns({ dataset_id: datasetId, case_id: caseId });
  if (!data?.items.length) return <p className="text-[12.5px] text-muted" data-testid="run-history-empty">No runs yet. Results are computed and stored when you run an analysis.</p>;
  return (
    <motion.ul variants={stagger(0.04)} initial="hidden" animate="show" className="space-y-1.5" data-testid="run-history">
      {data.items.map((r) => (
        <motion.li key={r.id} variants={fadeUp}>
          <button type="button" onClick={() => onSelect(r.id)} data-testid={`run-row-${r.id}`}
            className={cn("flex w-full items-center gap-3 rounded-md border px-3 py-2 text-left transition-colors hover:bg-elevated", selected === r.id ? "border-fg/50 bg-elevated" : "border-line-soft")}>
            <span className="num w-28 shrink-0 text-[11px] text-fg2">{r.id}</span>
            <span className="flex-1 truncate text-[12.5px] text-fg">{r.detector === "robust_z" ? "Robust Z" : "Isolation Forest"} · v{r.dataset_version}</span>
            <span className={cn("num text-[11px]", r.fault_interval_count ? "text-crit" : "text-muted")}>{r.fault_interval_count} fault</span>
            <span className="num hidden text-[10.5px] text-muted sm:inline">{fmtDateTime(r.created_at)}</span>
          </button>
        </motion.li>
      ))}
    </motion.ul>
  );
}
