import * as Dialog from "@radix-ui/react-dialog";
import { AnimatePresence, motion } from "framer-motion";
import { Fingerprint, X } from "lucide-react";
import type { EvidenceItem, Hypothesis } from "@/lib/types";
import { fmtDateTime } from "@/lib/utils";
import { KIND_META, ContributionBar } from "./EvidenceCard";
import { OriginTag } from "./OriginTag";
import { StatusBadge } from "./StatusBadge";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[120px_1fr] gap-3 border-b border-line-soft py-2.5 text-[12.5px]">
      <dt className="text-muted">{label}</dt>
      <dd className="min-w-0 break-words text-fg">{children}</dd>
    </div>
  );
}

export function EvidenceDrawer({ item, hypotheses, onClose }: { item: EvidenceItem | null; hypotheses: Hypothesis[]; onClose: () => void }) {
  return (
    <Dialog.Root open={!!item} onOpenChange={(o) => !o && onClose()}>
      <AnimatePresence>
        {item && (
          <Dialog.Portal forceMount>
            <Dialog.Overlay asChild forceMount>
              <motion.div className="fixed inset-0 z-40 bg-black/50" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} />
            </Dialog.Overlay>
            <Dialog.Content asChild forceMount aria-describedby={undefined}>
              <motion.aside
                data-testid="evidence-drawer"
                initial={{ x: "100%" }}
                animate={{ x: 0 }}
                exit={{ x: "100%" }}
                transition={{ type: "spring", stiffness: 380, damping: 40 }}
                className="fixed inset-y-0 right-0 z-50 flex w-full max-w-[480px] flex-col border-l border-line bg-surface shadow-2xl shadow-black/40 focus:outline-none"
              >
                <header className="flex items-start justify-between gap-4 border-b border-line p-5">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="num text-[12px] text-fg2">{item.evidence_id}</span>
                      <StatusBadge status={item.polarity} />
                      {item.synthetic && <OriginTag kind="synthetic" />}
                    </div>
                    <Dialog.Title className="mt-2 text-lg font-semibold leading-snug text-fg">{item.title}</Dialog.Title>
                  </div>
                  <Dialog.Close className="rounded-md p-1.5 text-fg2 hover:bg-elevated hover:text-fg" data-testid="evidence-drawer-close" aria-label="Close">
                    <X className="h-4 w-4" />
                  </Dialog.Close>
                </header>
                <div className="flex-1 space-y-6 overflow-y-auto p-5">
                  <p className="text-[13.5px] leading-relaxed text-fg2">{item.summary}</p>
                  {item.source.excerpt && (
                    <blockquote className="rounded-md border border-line bg-bg p-3 font-mono text-[12px] leading-relaxed text-fg">“{item.source.excerpt}”</blockquote>
                  )}
                  <section>
                    <h3 className="eyebrow mb-2">Contribution</h3>
                    <ContributionBar value={item.contribution} />
                    <div className="mt-2 flex items-center justify-between text-[12px]">
                      <span className="num text-fg">{item.contribution >= 0 ? "+" : ""}{item.contribution.toFixed(2)}</span>
                      <span className="flex items-center gap-2 text-muted">basis <OriginTag kind={item.contribution_basis === "computed" ? "computed" : "prior"} /></span>
                    </div>
                  </section>
                  <section>
                    <h3 className="eyebrow mb-1">Source</h3>
                    <dl>
                      <Row label="Kind">{KIND_META[item.kind].label}</Row>
                      <Row label="Source type"><span className="num">{item.source.source_type}</span></Row>
                      <Row label="Source ID"><span className="num">{item.source.source_id}</span></Row>
                      <Row label="Locator"><span className="num">{item.source.locator ?? "—"}</span></Row>
                      <Row label="Observed">{fmtDateTime(item.observed_start)}{item.observed_end && item.observed_end !== item.observed_start ? ` → ${fmtDateTime(item.observed_end)}` : ""}</Row>
                      <Row label="Recorded">{fmtDateTime(item.recorded_at)}</Row>
                    </dl>
                  </section>
                  <section>
                    <h3 className="eyebrow mb-2">Linked hypotheses</h3>
                    <ul className="space-y-1.5">
                      {item.hypothesis_ids.map((id) => (
                        <li key={id} className="flex items-center gap-2 text-[13px] text-fg">
                          <span className="num text-[11px] text-muted">{id}</span>
                          {hypotheses.find((h) => h.id === id)?.title ?? "Unknown"}
                        </li>
                      ))}
                    </ul>
                  </section>
                  <section>
                    <h3 className="eyebrow mb-2 flex items-center gap-1.5"><Fingerprint className="h-3 w-3" />Integrity & provenance</h3>
                    <dl>
                      <Row label="Content hash"><span className="num text-[11px] text-fg2" data-testid="evidence-content-hash">{item.content_hash}</span></Row>
                      <Row label="Generator"><span className="num">{item.provenance.generator}</span></Row>
                      <Row label="Seed"><span className="num">{item.provenance.seed ?? "—"}</span></Row>
                      <Row label="Provenance">{item.provenance.notes ?? item.provenance.source}</Row>
                    </dl>
                  </section>
                </div>
              </motion.aside>
            </Dialog.Content>
          </Dialog.Portal>
        )}
      </AnimatePresence>
    </Dialog.Root>
  );
}
