import { useState, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "@/lib/utils";

export interface TabDef { id: string; label: ReactNode; content?: ReactNode; count?: number }

export function TabBar({ tabs, value, onChange, layoutId, className }: {
  tabs: Omit<TabDef, "content">[]; value: string; onChange: (id: string) => void; layoutId: string; className?: string;
}) {
  return (
    <div role="tablist" className={cn("flex items-center gap-1 border-b border-line", className)}>
      {tabs.map((t) => {
        const active = t.id === value;
        return (
          <button
            key={t.id}
            role="tab"
            aria-selected={active}
            data-testid={`tab-${t.id}`}
            onClick={() => onChange(t.id)}
            className={cn("relative -mb-px px-3 py-2.5 text-[13px] font-medium transition-colors", active ? "text-fg" : "text-muted hover:text-fg2")}
          >
            <span className="flex items-center gap-2">
              {t.label}
              {t.count !== undefined && <span className="num rounded-sm bg-elevated px-1.5 text-[10.5px] text-fg2">{t.count}</span>}
            </span>
            {active && <motion.span layoutId={layoutId} className="absolute inset-x-2 -bottom-px h-px bg-fg" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
          </button>
        );
      })}
    </div>
  );
}

export function AnimatedTabs({ tabs, initial, layoutId = "tabs", className, onChange }: {
  tabs: TabDef[]; initial?: string; layoutId?: string; className?: string; onChange?: (id: string) => void;
}) {
  const [value, setValue] = useState(initial ?? tabs[0]?.id);
  const current = tabs.find((t) => t.id === value);
  return (
    <div className={className}>
      <TabBar tabs={tabs} value={value} layoutId={layoutId} onChange={(id) => { setValue(id); onChange?.(id); }} />
      <AnimatePresence mode="wait">
        <motion.div
          key={value}
          role="tabpanel"
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0, transition: { duration: 0.25 } }}
          exit={{ opacity: 0, transition: { duration: 0.12 } }}
          className="pt-5"
        >
          {current?.content}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
