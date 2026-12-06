import type { ReactNode } from "react";
import { motion } from "framer-motion";
import { fadeUp } from "@/lib/motion";
import { cn } from "@/lib/utils";
import { AnimatedNumber } from "./AnimatedNumber";
import { OriginTag, type OriginKind } from "./OriginTag";

interface MetricCardProps {
  label: string;
  value: number;
  digits?: number;
  unit?: string;
  hint?: ReactNode;
  icon?: ReactNode;
  tone?: "default" | "amber" | "crit" | "ok";
  origin?: OriginKind;
  testId: string;
}

const TONE = { default: "text-fg", amber: "text-amber", crit: "text-crit", ok: "text-ok" };

export function MetricCard({ label, value, digits = 0, unit, hint, icon, tone = "default", origin = "demo", testId }: MetricCardProps) {
  return (
    <motion.div variants={fadeUp} data-testid={testId} className="panel hover-lift flex min-h-[132px] flex-col justify-between p-5">
      <div className="flex items-start justify-between gap-2">
        <span className="text-[13px] font-medium text-fg2">{label}</span>
        <span className="text-muted [&_svg]:size-4">{icon}</span>
      </div>
      <div className="mt-4 flex items-baseline gap-1.5">
        <AnimatedNumber value={value} digits={digits} className={cn("num text-[32px] font-semibold leading-none tracking-tight", TONE[tone])} />
        {unit && <span className="num text-sm text-muted">{unit}</span>}
      </div>
      <div className="mt-3 flex items-center justify-between gap-2 text-xs text-muted">
        <span className="truncate">{hint}</span>
        <OriginTag kind={origin} />
      </div>
    </motion.div>
  );
}
