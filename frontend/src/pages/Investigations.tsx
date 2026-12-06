import { useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import { useCases } from "@/lib/queries";
import { fadeUp, stagger } from "@/lib/motion";
import { fmtDateTime, fmtNum } from "@/lib/utils";
import { PageHeader } from "@/components/common/PageHeader";
import { TabBar } from "@/components/common/AnimatedTabs";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag } from "@/components/common/OriginTag";
import { LoadingSkeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { EmptyState } from "@/components/common/EmptyState";

const TABS = [{ id: "all", label: "All" }, { id: "open", label: "Open" }, { id: "in_review", label: "In review" }, { id: "closed", label: "Closed" }];

export default function Investigations() {
  const [tab, setTab] = useState("all");
  const { data, isLoading, error, refetch } = useCases(tab === "all" ? undefined : tab);

  return (
    <div>
      <PageHeader eyebrow={<span className="flex items-center gap-2">Case files <OriginTag kind="synthetic" /></span>} title="Investigations"
        description="Every downtime event becomes a case file: signals, candidate causes and the evidence for and against each." />
      <TabBar tabs={TABS} value={tab} onChange={setTab} layoutId="case-tabs" className="mb-5" />
      {isLoading ? <LoadingSkeleton variant="table" /> : error ? <ErrorState error={error} onRetry={() => refetch()} /> : !data?.items.length ? (
        <EmptyState title="No cases in this view" />
      ) : (
        <div className="panel overflow-hidden">
          <div className="hidden grid-cols-[150px_1fr_150px_110px_100px_120px_24px] gap-4 border-b border-line bg-surface px-5 py-2.5 text-[11.5px] text-muted lg:grid">
            <span>Case</span><span>Title / asset</span><span>Opened</span><span>Status</span><span className="text-right">Downtime</span><span className="text-right">Hyp. / Evid.</span><span />
          </div>
          <motion.ul variants={stagger(0.05)} initial="hidden" animate="show" data-testid="case-list">
            {data.items.map((c) => (
              <motion.li key={c.id} variants={fadeUp} className="border-b border-line-soft last:border-0">
                <Link to={`/investigations/${c.id}`} data-testid={`case-row-${c.id}`}
                  className="group grid grid-cols-1 gap-2 px-5 py-4 transition-colors hover:bg-elevated lg:grid-cols-[150px_1fr_150px_110px_100px_120px_24px] lg:items-center lg:gap-4">
                  <span className="num text-[12px] text-fg2">{c.id}</span>
                  <span className="min-w-0">
                    <span className="block truncate text-[14px] text-fg">{c.title}</span>
                    <span className="block truncate text-[12px] text-muted">{c.asset_name}</span>
                  </span>
                  <span className="num text-[12px] text-fg2">{fmtDateTime(c.opened_at)}</span>
                  <span><StatusBadge status={c.status} /></span>
                  <span className="num text-[13px] text-fg lg:text-right">{c.downtime_hours ? `${fmtNum(c.downtime_hours)} h` : "—"}</span>
                  <span className="num text-[13px] text-fg2 lg:text-right">{c.hypothesis_count} / {c.evidence_count}</span>
                  <ArrowRight className="hidden h-4 w-4 text-muted transition-transform group-hover:translate-x-0.5 lg:block" />
                </Link>
              </motion.li>
            ))}
          </motion.ul>
        </div>
      )}
    </div>
  );
}
