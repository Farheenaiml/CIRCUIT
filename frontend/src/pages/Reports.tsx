import { FileText } from "lucide-react";
import { useReports } from "@/lib/queries";
import { PageHeader } from "@/components/common/PageHeader";
import { PhasePlaceholder } from "@/components/common/PhasePlaceholder";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingSkeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { fmtDate } from "@/lib/utils";

export default function Reports() {
  const { data, isLoading, error, refetch } = useReports();
  return (
    <div>
      <PageHeader eyebrow="Reporting" title="Reports" description="Auditable investigation reports that cite evidence IDs and content hashes." />
      <PhasePlaceholder
        phase={8}
        title="Auditable report generation"
        modules={["reporting"]}
        description="Reports will be assembled from a case's evidence, hypotheses, reviews and ledger, exported as PDF and stored with the case. The report listing endpoint is live; generation is not."
        capabilities={["Executive summary with ranked causes and confidence basis", "Evidence appendix with source excerpts and hashes", "PDF and JSON export, versioned per case"]}
        contracts={["InvestigationReport"]}
      >
        <section className="panel p-6" data-testid="reports-list">
          <h3 className="eyebrow mb-4">Stored reports</h3>
          {isLoading ? <LoadingSkeleton variant="table" /> : error ? <ErrorState error={error} onRetry={() => refetch()} /> : !data?.items.length ? (
            <EmptyState icon={<FileText />} title="No reports yet" description="Reports will appear here once generation ships in Phase 8." />
          ) : (
            <ul className="divide-y divide-line-soft">
              {data.items.map((r) => <li key={r.id} className="flex justify-between py-2.5 text-[13px]"><span className="text-fg">{r.title}</span><span className="num text-muted">{fmtDate(r.created_at)}</span></li>)}
            </ul>
          )}
        </section>
      </PhasePlaceholder>
    </div>
  );
}
