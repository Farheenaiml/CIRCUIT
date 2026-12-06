import { motion } from "framer-motion";
import { ArrowDown, ArrowUp, Minus } from "lucide-react";
import type { CfResult } from "@/lib/types";
import { cn } from "@/lib/utils";

function Bar({ value, tone }: { value: number; tone: string }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-elevated">
      <motion.div className={cn("h-full rounded-full", tone)} initial={false} animate={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} transition={{ duration: 0.45 }} />
    </div>
  );
}

export function RankingCompare({ r, pending }: { r: CfResult; pending: boolean }) {
  const rows = [...r.deltas].sort((a, b) => a.modified_rank - b.modified_rank);
  return (
    <section className={cn("panel p-5 transition-opacity", pending && "opacity-70")} data-testid="cf-compare">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h3 className="eyebrow">Original vs modified ranking</h3>
        <span className="font-mono text-[10.5px] text-muted">engine {r.engine} · {r.analysis_id}</span>
      </div>
      {r.leader_changed && (
        <p className="mb-3 rounded-md border border-amber/40 bg-amber/10 px-3 py-2 text-[12.5px] text-amber" data-testid="cf-leader-changed">
          The leading cause changes under this scenario.
        </p>
      )}
      <div className="hidden grid-cols-[1fr_120px_120px_70px_110px] gap-3 border-b border-line pb-2 font-mono text-[10px] uppercase tracking-[0.08em] text-muted md:grid">
        <span>Hypothesis</span><span>Original</span><span>Modified</span><span>Δ score</span><span>Contradiction</span>
      </div>
      <ul>
        {rows.map((d) => (
          <motion.li layout key={d.hypothesis_id} transition={{ duration: 0.35 }} data-testid={`cf-row-${d.hypothesis_id}`}
            className="grid gap-2 border-b border-line-soft py-3 last:border-0 md:grid-cols-[1fr_120px_120px_70px_110px] md:items-center md:gap-3">
            <div className="flex min-w-0 items-center gap-2">
              <span className="num w-6 text-[15px] font-semibold text-fg">#{d.modified_rank}</span>
              {d.rank_change > 0 ? <ArrowUp className="h-3.5 w-3.5 text-ok" /> : d.rank_change < 0 ? <ArrowDown className="h-3.5 w-3.5 text-crit" /> : <Minus className="h-3.5 w-3.5 text-muted" />}
              <span className="truncate text-[13px] text-fg">{d.title}</span>
            </div>
            <div className="space-y-1"><span className="num text-[11.5px] text-muted">#{d.original_rank} · {d.original_score.toFixed(3)}</span><Bar value={d.original_score} tone="bg-fg2/60" /></div>
            <div className="space-y-1"><span className="num text-[11.5px] text-fg" data-testid={`cf-modified-score-${d.hypothesis_id}`}>#{d.modified_rank} · {d.modified_score.toFixed(3)}</span><Bar value={d.modified_score} tone="bg-fg" /></div>
            <span className={cn("num text-[12px]", d.delta_score > 0.0005 ? "text-ok" : d.delta_score < -0.0005 ? "text-crit" : "text-muted")} data-testid={`cf-delta-${d.hypothesis_id}`}>
              {d.delta_score > 0 ? "+" : ""}{d.delta_score.toFixed(3)}
            </span>
            <span className="num text-[11.5px] text-muted">{d.original_contradiction.toFixed(2)} → <span className="text-fg2">{d.modified_contradiction.toFixed(2)}</span></span>
          </motion.li>
        ))}
      </ul>
      {!r.original_matches_stored && <p className="mt-3 text-[11.5px] text-amber">Stored inputs changed since this ranking was saved; the original column is a fresh recompute.</p>}
      {r.unknown_refs.length > 0 && <p className="mt-2 text-[11.5px] text-amber">Ignored unknown IDs: {r.unknown_refs.join(", ")}</p>}
    </section>
  );
}
