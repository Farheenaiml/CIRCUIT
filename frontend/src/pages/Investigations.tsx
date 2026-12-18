import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight, Plus, X } from "lucide-react";
import { useCases, useCreateInvestigation, useDatasets } from "@/lib/queries";
import { fadeUp, stagger } from "@/lib/motion";
import { fmtDateTime, fmtNum } from "@/lib/utils";
import { PageHeader } from "@/components/common/PageHeader";
import { TabBar } from "@/components/common/AnimatedTabs";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag } from "@/components/common/OriginTag";
import { LoadingSkeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { EmptyState } from "@/components/common/EmptyState";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";

const TABS = [{ id: "all", label: "All" }, { id: "open", label: "Open" }, { id: "in_review", label: "In review" }, { id: "closed", label: "Closed" }];

export default function Investigations() {
  const [tab, setTab] = useState("all");
  const [creating, setCreating] = useState(false);
  const { data, isLoading, error, refetch } = useCases(tab === "all" ? undefined : tab);
  const { data: datasets } = useDatasets();
  const create = useCreateInvestigation();
  const navigate = useNavigate();
  const [datasetId, setDatasetId] = useState("");
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [severity, setSeverity] = useState<"low" | "medium" | "high" | "critical">("high");
  const [tripAt, setTripAt] = useState("");
  const [causeText, setCauseText] = useState("");
  const uploaded = datasets?.items.filter((ds) => ds.origin === "uploaded" && ds.asset_id) ?? [];
  const selectedDataset = uploaded.find((ds) => ds.id === datasetId);
  const createError = create.error instanceof ApiError ? create.error.message : create.error?.message;

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!datasetId) return;
    const candidate_causes = causeText.split(/\r?\n/).map((cause) => cause.trim()).filter(Boolean);
    create.mutate({
      dataset_id: datasetId,
      title: title.trim(),
      summary: summary.trim(),
      severity,
      ...(tripAt ? { downtime_start: new Date(tripAt).toISOString() } : {}),
      candidate_causes,
    }, {
      onSuccess: (detail) => navigate(`/investigations/${detail.case.id}`),
    });
  };

  return (
    <div>
      <PageHeader eyebrow="Case files" title="Investigations"
        description="Create an investigation from an uploaded dataset, then run detection, root-cause analysis, and evidence-grounded AI review."
        actions={<Button variant="primary" onClick={() => setCreating((value) => !value)}><Plus /> New investigation</Button>} />
      {creating && (
        <form onSubmit={submit} className="panel mb-6 space-y-4 p-5" data-testid="create-investigation-form">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h2 className="text-[15px] font-medium text-fg">Start from uploaded data</h2>
              <p className="mt-1 text-[12px] text-muted">Only datasets linked to an asset are available. Synthetic seed datasets are excluded.</p>
            </div>
            <button type="button" aria-label="Close form" onClick={() => setCreating(false)} className="text-muted hover:text-fg"><X className="h-4 w-4" /></button>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1.5 block text-[12px] text-fg2">Uploaded dataset</span>
              <select required value={datasetId} onChange={(event) => setDatasetId(event.target.value)} data-testid="create-case-dataset"
                className="h-9 w-full rounded-md border border-line bg-surface px-2.5 text-[13px] text-fg outline-none focus:border-fg2/60">
                <option value="">Select a dataset</option>
                {uploaded.map((ds) => <option key={ds.id} value={ds.id}>{ds.name} · {ds.id}</option>)}
              </select>
              {!uploaded.length && <span className="mt-1 block text-[11px] text-amber">Upload a CSV and link it to an asset first.</span>}
              {selectedDataset && <span className="mt-1 block text-[11px] text-muted">Linked asset: {selectedDataset.asset_id}</span>}
            </label>
            <label className="block">
              <span className="mb-1.5 block text-[12px] text-fg2">Investigation title</span>
              <input required minLength={3} maxLength={160} value={title} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Compressor vibration trip"
                data-testid="create-case-title" className="h-9 w-full rounded-md border border-line bg-surface px-3 text-[13px] text-fg outline-none placeholder:text-muted focus:border-fg2/60" />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-[12px] text-fg2">Severity</span>
              <select value={severity} onChange={(event) => setSeverity(event.target.value as typeof severity)}
                className="h-9 w-full rounded-md border border-line bg-surface px-2.5 text-[13px] text-fg outline-none focus:border-fg2/60">
                {["low", "medium", "high", "critical"].map((item) => <option key={item} value={item}>{item}</option>)}
              </select>
            </label>
            <label className="block">
              <span className="mb-1.5 block text-[12px] text-fg2">Trip time (optional)</span>
              <input type="datetime-local" value={tripAt} onChange={(event) => setTripAt(event.target.value)}
                className="h-9 w-full rounded-md border border-line bg-surface px-3 text-[13px] text-fg outline-none focus:border-fg2/60" />
            </label>
          </div>
          <label className="block">
            <span className="mb-1.5 block text-[12px] text-fg2">Incident summary (optional)</span>
            <textarea maxLength={2000} rows={2} value={summary} onChange={(event) => setSummary(event.target.value)}
              className="w-full rounded-md border border-line bg-surface px-3 py-2 text-[13px] text-fg outline-none focus:border-fg2/60" />
          </label>
          <label className="block">
            <span className="mb-1.5 block text-[12px] text-fg2">Candidate causes (required, one per line; up to 12)</span>
            <textarea required maxLength={2400} rows={3} value={causeText} onChange={(event) => setCauseText(event.target.value)} placeholder={"Bearing wear\nLubricant degradation"}
              className="w-full rounded-md border border-line bg-surface px-3 py-2 text-[13px] text-fg outline-none placeholder:text-muted focus:border-fg2/60" />
            <span className="mt-1 block text-[11px] text-muted">These are your investigation hypotheses, not AI-generated findings. Enter at least one so RCA, counterfactuals, and reviews have a defined target.</span>
          </label>
          {createError && <p role="alert" className="rounded-md border border-crit/30 bg-crit-bg px-3 py-2 text-[13px] text-crit">{createError}</p>}
          <div className="flex justify-end">
            <Button type="submit" variant="primary" disabled={!uploaded.length || create.isPending} data-testid="create-case-submit">
              {create.isPending ? "Creating…" : "Create investigation"}
            </Button>
          </div>
        </form>
      )}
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
                  <span className="flex items-center gap-2">
                    <span className="num text-[12px] text-fg2">{c.id}</span>
                    <OriginTag kind={c.synthetic ? "synthetic" : "uploaded"} />
                  </span>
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
