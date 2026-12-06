import type { ReactNode } from "react";
import { motion } from "framer-motion";
import { Inbox } from "lucide-react";
import { cn } from "@/lib/utils";

export function EmptyState({ title, description, icon, action, className, testId = "empty-state" }: {
  title: string; description?: ReactNode; icon?: ReactNode; action?: ReactNode; className?: string; testId?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      data-testid={testId}
      className={cn("flex flex-col items-center justify-center rounded-lg border border-dashed border-line px-6 py-12 text-center", className)}
    >
      <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-md border border-line bg-surface text-fg2 [&_svg]:size-4">
        {icon ?? <Inbox />}
      </div>
      <h3 className="text-[15px] font-medium text-fg">{title}</h3>
      {description && <p className="mt-1.5 max-w-md text-[13px] leading-relaxed text-muted">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </motion.div>
  );
}
