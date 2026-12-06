import { useState } from "react";
import { Link } from "react-router-dom";
import type { CaseDetail } from "@/lib/types";
import { useRcaAnalyses } from "@/lib/queries";
import { useUI } from "@/store/ui";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorState } from "@/components/common/ErrorState";
import { Skeleton } from "@/components/common/LoadingSkeleton";
import { RecordDrawer } from "@/components/rca/RecordDrawer";
import { ReviewCard } from "./ReviewCard";

export function ReviewPanel({ d }: { d: CaseDetail }) {
  const { data, isLoading, error, refetch } = useRcaAnalyses({ case_id: d.case.id });
  const inspect = useUI((s) => s.inspectEvidence);
  const [record, setRecord] = useState<string | null>(null);
  const evIds = new Set(d.evidence.map((e) => e.evidence_id));
  const open = (id: string) => (evIds.has(id) ? inspect(id) : setRecord(id));
  const a = data?.items[0];
  if (isLoading) return <Skeleton className="h-72" />;
  if (error) return <ErrorState error={error} title="Could not load RCA analyses" onRetry={() => refetch()} />;
  if (!a || !a.hypotheses.length) return <EmptyState title="Rank root causes first" description="The Investigator and Skeptic review the latest computed ranking from the Root cause tab." testId="review-needs-rca" />;
  return (
    <div className="space-y-4" data-testid="review-panel">
      <p className="text-[12px] text-muted">
        Reviewing <span className="num text-fg2">{a.id}</span> (latest ranking). Opinions are validated against stored records and never modify scores.
        {" "}<Link to={`/investigations/${d.case.id}/counterfactual`} className="text-fg2 underline-offset-4 hover:underline" data-testid="review-open-counterfactual">Test them in the Counterfactual lab →</Link>
      </p>
      <div className="grid gap-4 2xl:grid-cols-2">
        <ReviewCard key={`i-${a.id}`} analysisId={a.id} role="investigator" onOpen={open} />
        <ReviewCard key={`s-${a.id}`} analysisId={a.id} role="skeptic" onOpen={open} />
      </div>
      <RecordDrawer id={record} onClose={() => setRecord(null)} />
    </div>
  );
}
