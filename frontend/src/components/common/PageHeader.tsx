import type { ReactNode } from "react";
import { motion } from "framer-motion";
import { fadeUp, stagger } from "@/lib/motion";

export function PageHeader({ eyebrow, title, description, actions }: {
  eyebrow?: ReactNode; title: ReactNode; description?: ReactNode; actions?: ReactNode;
}) {
  return (
    <motion.header variants={stagger(0.05)} initial="hidden" animate="show" className="mb-8 flex flex-wrap items-end justify-between gap-6">
      <div className="min-w-0 max-w-3xl">
        {eyebrow && <motion.div variants={fadeUp} className="eyebrow mb-3">{eyebrow}</motion.div>}
        <motion.h1 variants={fadeUp} className="text-3xl font-semibold tracking-tight text-fg sm:text-4xl" data-testid="page-title">
          {title}
        </motion.h1>
        {description && <motion.p variants={fadeUp} className="mt-3 text-[15px] leading-relaxed text-fg2">{description}</motion.p>}
      </div>
      {actions && <motion.div variants={fadeUp} className="flex flex-wrap items-center gap-2">{actions}</motion.div>}
    </motion.header>
  );
}
