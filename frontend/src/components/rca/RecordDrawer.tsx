import * as Dialog from "@radix-ui/react-dialog";
import { AnimatePresence, motion } from "framer-motion";
import { Fingerprint, X } from "lucide-react";
import { useRecord } from "@/lib/queries";
import { Skeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";

const fmt = (v: unknown) => (v === null || v === undefined ? "—" : typeof v === "object" ? JSON.stringify(v).slice(0, 220) : String(v));

function Body({ id }: { id: string }) {
  const { data, isLoading, error } = useRecord(id);
  if (isLoading) return <Skeleton className="h-64" />;
  if (error || !data) return <ErrorState error={error} title="Could not resolve record" />;
  const rows = Object.entries(data.record).filter(([k]) => !["timestamps", "values", "lineage", "baselines"].includes(k));
  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2 font-mono text-[11px] text-muted"><span className="uppercase tracking-[0.1em]">{data.ref_type.replace("_", " ")}</span></div>
      <dl>
        {rows.map(([k, v]) => (
          <div key={k} className="grid grid-cols-[130px_1fr] gap-3 border-b border-line-soft py-2 text-[12px]">
            <dt className="text-muted">{k}</dt><dd className="num min-w-0 break-words text-fg">{fmt(v)}</dd>
          </div>
        ))}
      </dl>
      <div>
        <h3 className="eyebrow mb-1 flex items-center gap-1.5"><Fingerprint className="h-3 w-3" />Content hash</h3>
        <p className="num break-all text-[11px] text-fg2" data-testid="record-drawer-hash">{data.content_hash ?? "—"}</p>
      </div>
    </div>
  );
}

export function RecordDrawer({ id, onClose }: { id: string | null; onClose: () => void }) {
  return (
    <Dialog.Root open={!!id} onOpenChange={(o) => !o && onClose()}>
      <AnimatePresence>
        {id && (
          <Dialog.Portal forceMount>
            <Dialog.Overlay asChild forceMount>
              <motion.div className="fixed inset-0 z-40 bg-black/50" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} />
            </Dialog.Overlay>
            <Dialog.Content asChild forceMount aria-describedby={undefined}>
              <motion.aside data-testid="record-drawer" initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }} transition={{ type: "spring", stiffness: 380, damping: 40 }}
                className="fixed inset-y-0 right-0 z-50 flex w-full max-w-[480px] flex-col border-l border-line bg-surface shadow-2xl shadow-black/40 focus:outline-none">
                <header className="flex items-start justify-between gap-4 border-b border-line p-5">
                  <Dialog.Title className="num text-[15px] font-semibold text-fg">{id}</Dialog.Title>
                  <Dialog.Close className="rounded-md p-1.5 text-fg2 hover:bg-elevated hover:text-fg" data-testid="record-drawer-close" aria-label="Close"><X className="h-4 w-4" /></Dialog.Close>
                </header>
                <div className="flex-1 overflow-y-auto p-5"><Body id={id} /></div>
              </motion.aside>
            </Dialog.Content>
          </Dialog.Portal>
        )}
      </AnimatePresence>
    </Dialog.Root>
  );
}
