import type { ReactNode } from "react";
import { motion } from "framer-motion";
import { Lock } from "lucide-react";
import { useModules } from "@/lib/queries";
import { fadeUp, stagger } from "@/lib/motion";
import { cn } from "@/lib/utils";
import { StatusBadge } from "./StatusBadge";

const PHASES = ["Foundation", "Ingestion", "Detection", "Evidence", "Reasoning", "Robustness", "Replay & ledger", "Benchmark & reports"];

interface PhasePlaceholderProps {
  phase: number;
  title: string;
  description: string;
  capabilities: string[];
  contracts: string[];
  modules: string[];
  children?: ReactNode;
}

export function PhasePlaceholder({ phase, title, description, capabilities, contracts, modules, children }: PhasePlaceholderProps) {
  const { data } = useModules();
  const mods = (data ?? []).filter((m) => modules.includes(m.module));
  return (
    <motion.section variants={stagger(0.06)} initial="hidden" animate="show" data-testid="phase-placeholder" className="space-y-6">
      <motion.div variants={fadeUp} className="panel relative overflow-hidden p-8">
        <div className="tech-grid pointer-events-none absolute inset-0 opacity-60" />
        <div className="relative flex flex-wrap items-start justify-between gap-8">
          <div className="max-w-2xl">
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-sm border border-amber/40 px-2 py-0.5 font-mono text-[11px] font-semibold tracking-[0.12em] text-amber" data-testid="phase-badge">
                <Lock className="h-3 w-3" /> COMING IN PHASE {phase}
              </span>
              <span className="eyebrow">Not functional yet</span>
            </div>
            <h2 className="mt-4 text-2xl font-semibold tracking-tight text-fg">{title}</h2>
            <p className="mt-3 text-[14.5px] leading-relaxed text-fg2">{description}</p>
          </div>
          <div className="num text-[96px] font-semibold leading-none text-elevated" aria-hidden>{String(phase).padStart(2, "0")}</div>
        </div>
        <div className="relative mt-8 grid grid-cols-8 gap-1.5" aria-label={`Roadmap: phase ${phase} of 8`}>
          {PHASES.map((p, i) => (
            <div key={p} className="space-y-1.5">
              <div className={cn("h-1 rounded-full", i === 0 ? "bg-ok" : i + 1 === phase ? "bg-amber" : "bg-elevated")} />
              <span className={cn("hidden font-mono text-[10px] lg:block", i + 1 === phase ? "text-amber" : "text-muted")}>P{i + 1} {p}</span>
            </div>
          ))}
        </div>
      </motion.div>

      <div className="grid gap-6 lg:grid-cols-2">
        <motion.div variants={fadeUp} className="panel p-6">
          <h3 className="eyebrow mb-4">Planned capabilities</h3>
          <ul className="space-y-3">
            {capabilities.map((c) => (
              <li key={c} className="flex gap-3 text-[13.5px] leading-relaxed text-fg2">
                <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-muted" />{c}
              </li>
            ))}
          </ul>
        </motion.div>
        <motion.div variants={fadeUp} className="panel p-6">
          <h3 className="eyebrow mb-4">Contracts already defined</h3>
          <div className="flex flex-wrap gap-2">
            {contracts.map((c) => <code key={c} className="num rounded-sm border border-line bg-surface px-2 py-1 text-[12px] text-fg">{c}</code>)}
          </div>
          <h3 className="eyebrow mb-3 mt-6">Service boundary status</h3>
          <ul className="space-y-2">
            {mods.map((m) => (
              <li key={m.module} className="flex items-center justify-between gap-3 text-[13px]">
                <span className="text-fg">{m.title} <span className="num text-muted">/{m.module}</span></span>
                <StatusBadge status={m.status} />
              </li>
            ))}
          </ul>
        </motion.div>
      </div>
      {children}
    </motion.section>
  );
}
