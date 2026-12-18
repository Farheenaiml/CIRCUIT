import { useState } from "react";
import { Download, FileText } from "lucide-react";
import { downloadReport } from "@/lib/api";
import { useCases, useGenerateReport, useReports } from "@/lib/queries";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingSkeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { Button } from "@/components/ui/button";
import { fmtDate } from "@/lib/utils";

export default function Reports() {
  const [downloadError, setDownloadError] = useState("");
  const { data, isLoading, error, refetch } = useReports();
  const cases = useCases();
  const generate = useGenerateReport();
  const download = async (reportId: string, format: "json" | "pdf") => {
    setDownloadError("");
    try {
      await downloadReport(reportId, format);
    } catch (reason) {
      setDownloadError(reason instanceof Error ? reason.message : "Report download failed.");
    }
  };
  return (
    <div>
      <PageHeader eyebrow="Reporting" title="Reports" description="Stored JSON investigation snapshots with source-resolved citations and explicit integrity status; download as JSON or PDF." />
      <div className="space-y-6">
        <section className="panel p-6" data-testid="reports-generate">
          <div className="mb-4">
            <h3 className="eyebrow">Generate an investigation export</h3>
            <p className="mt-2 text-[12.5px] leading-relaxed text-muted">Exports use the latest stored deterministic RCA. Reports remain drafts unless every citation resolves and the case ledger is complete and verified.</p>
          </div>
          {cases.isLoading ? <LoadingSkeleton variant="table" /> : cases.error ? <ErrorState error={cases.error} title="Could not load investigations" /> : !cases.data?.items.length ? (
            <EmptyState icon={<FileText />} title="No investigations available" description="Investigations will appear here when available." />
          ) : (
            <ul className="divide-y divide-line-soft">
              {cases.data.items.map((c) => (
                <li key={c.id} className="flex flex-wrap items-center justify-between gap-3 py-3" data-testid={`report-case-${c.id}`}>
                  <div className="min-w-0">
                    <p className="truncate text-[13px] text-fg">{c.title}</p>
                    <p className="num mt-0.5 text-[10.5px] text-muted">{c.id} · {c.asset_name} · {fmtDate(c.opened_at)}</p>
                  </div>
                  <Button size="sm" variant="secondary" disabled={generate.isPending}
                    onClick={() => generate.mutate(c.id, { onSuccess: (report) => {
                      void download(report.id, "json");
                    } })}
                    data-testid={`report-generate-${c.id}`}>
                    <FileText />{generate.isPending ? "Generating…" : "Generate JSON"}
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {downloadError && <p role="alert" className="mt-4 text-[12.5px] text-crit">{downloadError}</p>}
          {generate.error && <div className="mt-4"><ErrorState error={generate.error} title="Report generation failed" /></div>}
        </section>

        <section className="panel p-6" data-testid="reports-list">
          <h3 className="eyebrow mb-4">Stored reports</h3>
          {isLoading ? <LoadingSkeleton variant="table" /> : error ? <ErrorState error={error} onRetry={() => refetch()} /> : !data?.items.length ? (
            <EmptyState icon={<FileText />} title="No reports yet" description="Generate a JSON export from an investigation above." />
          ) : (
            <ul className="divide-y divide-line-soft">
              {data.items.map((r) => (
                <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5 text-[13px]">
                  <div className="min-w-0">
                    <p className="truncate text-fg">{r.title}</p>
                    <p className="num mt-0.5 text-[10.5px] text-muted">{r.id} · {r.status.toUpperCase()} · integrity {r.verification_status.toUpperCase()} · {fmtDate(r.created_at)}</p>
                  </div>
                  {r.file_path && r.format === "json" && (
                    <div className="flex items-center gap-1">
                      <Button size="sm" variant="ghost" onClick={() => void download(r.id, "json")} data-testid={`report-download-${r.id}`}>
                        <Download />Download JSON
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => void download(r.id, "pdf")} data-testid={`report-download-pdf-${r.id}`}>
                        <Download />Download PDF
                      </Button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
