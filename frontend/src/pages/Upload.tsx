import { useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, CheckCircle2, FileSpreadsheet, UploadCloud, X } from "lucide-react";
import { useAssets, useDataset, useDatasets, useUploadDataset } from "@/lib/queries";
import { ApiError } from "@/lib/api";
import type { DatasetDetail } from "@/lib/types";
import { cn, fmtDateTime, fmtNum } from "@/lib/utils";
import { fadeUp, stagger } from "@/lib/motion";
import { PageHeader } from "@/components/common/PageHeader";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OriginTag, originKindFor } from "@/components/common/OriginTag";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingSkeleton, Skeleton } from "@/components/common/LoadingSkeleton";

export function QualityReport({ detail }: { detail: DatasetDetail }) {
  const v = detail.versions[detail.versions.length - 1];
  const q = detail.quality;
  const cols = Object.keys(detail.preview_rows[0] ?? {});
  return (
    <motion.div variants={stagger(0.05)} initial="hidden" animate="show" className="space-y-5" data-testid="dataset-quality-report">
      <motion.div variants={fadeUp} className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[["Rows", fmtNum(v?.row_count, 0)], ["Columns", String(v?.columns.length ?? "—")], ["Median interval", q?.median_interval_seconds ? `${fmtNum(q.median_interval_seconds, 0)} s` : "—"], ["Size", v ? `${fmtNum(v.file_size_bytes / 1024, 1)} KB` : "—"]].map(([l, val]) => (
          <div key={l} className="rounded-md border border-line-soft bg-surface p-3">
            <div className="text-[11.5px] text-muted">{l}</div>
            <div className="num mt-1 text-[18px] font-semibold text-fg">{val}</div>
          </div>
        ))}
      </motion.div>
      <motion.div variants={fadeUp} className="flex flex-wrap items-center gap-x-6 gap-y-1 font-mono text-[11px] text-muted">
        <span>range {fmtDateTime(v?.time_start)} → {fmtDateTime(v?.time_end)}</span>
        <span className="break-all">sha256 {v?.sha256.slice(0, 20)}…</span>
        <span className="flex items-center gap-1.5">checks <OriginTag kind="computed" /></span>
      </motion.div>
      <motion.ul variants={fadeUp} className="divide-y divide-line-soft rounded-md border border-line-soft">
        {q?.checks.map((c) => (
          <li key={c.name} className="flex items-center justify-between gap-3 px-3 py-2.5 text-[13px]">
            <span className="num text-fg">{c.name}</span>
            <span className="flex items-center gap-3"><span className="text-[12px] text-muted">{c.detail}</span><StatusBadge status={c.status} /></span>
          </li>
        ))}
      </motion.ul>
      {cols.length > 0 && (
        <motion.div variants={fadeUp} className="overflow-x-auto rounded-md border border-line-soft">
          <table className="w-full text-left text-[12px]">
            <thead className="bg-surface text-muted">
              <tr>{cols.map((c) => <th key={c} className="whitespace-nowrap px-3 py-2 font-medium">{c}</th>)}</tr>
            </thead>
            <tbody>
              {detail.preview_rows.map((r, i) => (
                <tr key={i} className="border-t border-line-soft">
                  {cols.map((c) => <td key={c} className="num whitespace-nowrap px-3 py-1.5 text-fg2">{r[c] === null ? "∅" : String(r[c])}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </motion.div>
      )}
    </motion.div>
  );
}

function UploadForm({ onDone }: { onDone: (d: DatasetDetail) => void }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [assetId, setAssetId] = useState("");
  const [drag, setDrag] = useState(false);
  const [progress, setProgress] = useState(0);
  const { data: assets } = useAssets();
  const { data: allDatasets } = useDatasets();
  const [params] = useSearchParams();
  const [versionOf, setVersionOf] = useState(params.get("dataset") ?? "");
  const uploaded = allDatasets?.items.filter((d) => d.origin === "uploaded") ?? [];
  const upload = useUploadDataset(setProgress);

  const pick = (f: File | undefined) => { if (f) { setFile(f); setName((n) => n || f.name.replace(/\.csv$/i, "")); upload.reset(); } if (inputRef.current) inputRef.current.value = ""; };
  const submit = () => {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    form.append("name", name || file.name);
    if (assetId) form.append("asset_id", assetId);
    if (versionOf) form.append("dataset_id", versionOf);
    setProgress(0);
    upload.mutate(form, { onSuccess: (d) => { onDone(d); setFile(null); setName(""); } });
  };
  const err = upload.error instanceof ApiError ? upload.error : null;

  return (
    <div className="panel p-6">
      <div
        role="button"
        tabIndex={0}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && inputRef.current?.click()}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }}
        data-testid="upload-dropzone"
        className={cn("tech-grid flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-6 py-14 text-center transition-colors",
          drag ? "border-fg bg-elevated" : "border-line bg-surface hover:border-fg2/50")}
      >
        <UploadCloud className="h-6 w-6 text-fg2" />
        <p className="mt-4 text-[14.5px] text-fg">Drop a sensor CSV here, or click to browse</p>
        <p className="mt-1.5 text-[12.5px] text-muted">A timestamp column plus one or more numeric channels. Max 50 MB.</p>
        <input ref={inputRef} type="file" accept=".csv,text/csv" className="hidden" data-testid="upload-file-input" onChange={(e) => pick(e.target.files?.[0])} />
      </div>
      <AnimatePresence>
        {file && (
          <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
            <div className="mt-5 flex items-center gap-3 rounded-md border border-line-soft bg-surface p-3">
              <FileSpreadsheet className="h-4 w-4 text-fg2" />
              <span className="num flex-1 truncate text-[12.5px] text-fg" data-testid="upload-selected-file">{file.name}</span>
              <span className="num text-[11px] text-muted">{fmtNum(file.size / 1024, 1)} KB</span>
              <button type="button" onClick={() => setFile(null)} aria-label="Remove file" className="text-muted hover:text-fg"><X className="h-4 w-4" /></button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1.5 block text-[12.5px] text-fg2">Dataset name</span>
          <input value={name} onChange={(e) => setName(e.target.value)} data-testid="upload-name-input" placeholder="e.g. C-201 January export"
            className="h-9 w-full rounded-md border border-line bg-surface px-3 text-[13px] text-fg outline-none placeholder:text-muted focus:border-fg2/60" />
        </label>
        <label className="block">
          <span className="mb-1.5 block text-[12.5px] text-fg2">Link to asset (optional)</span>
          <select value={assetId} onChange={(e) => setAssetId(e.target.value)} data-testid="upload-asset-select"
            className="h-9 w-full rounded-md border border-line bg-surface px-2.5 text-[13px] text-fg outline-none focus:border-fg2/60">
            <option value="">Unlinked</option>
            {assets?.items.map((a) => <option key={a.id} value={a.id}>{a.tag} — {a.name}</option>)}
          </select>
        </label>
      </div>
      {uploaded.length > 0 && (
        <label className="mt-4 block">
          <span className="mb-1.5 block text-[12.5px] text-fg2">Store as</span>
          <select value={versionOf} onChange={(e) => setVersionOf(e.target.value)} data-testid="upload-version-of-select"
            className="h-9 w-full rounded-md border border-line bg-surface px-2.5 text-[13px] text-fg outline-none focus:border-fg2/60">
            <option value="">A new dataset</option>
            {uploaded.map((d) => <option key={d.id} value={d.id}>New version of {d.id} — {d.name} (now v{d.current_version})</option>)}
          </select>
        </label>
      )}
      {upload.isPending && (
        <div className="mt-5" data-testid="upload-progress">
          <div className="h-1 overflow-hidden rounded-full bg-elevated">
            <motion.div className="h-full bg-fg" animate={{ width: `${Math.max(progress, 8)}%` }} transition={{ ease: "easeOut" }} />
          </div>
          <p className="num mt-1.5 text-[11px] text-muted">{progress < 100 ? `Uploading ${progress}%` : "Profiling…"}</p>
        </div>
      )}
      {err && <p role="alert" className="mt-4 rounded-md border border-crit/30 bg-crit-bg px-3 py-2 text-[13px] text-crit" data-testid="upload-error">{err.message}</p>}
      <div className="mt-6 flex justify-end">
        <Button variant="primary" onClick={submit} disabled={!file || upload.isPending} data-testid="upload-submit-button">
          <UploadCloud /> {upload.isPending ? "Uploading…" : "Upload & profile"}
        </Button>
      </div>
    </div>
  );
}

export default function Upload() {
  const [selected, setSelected] = useState<string | null>(null);
  const [justUploaded, setJustUploaded] = useState<DatasetDetail | null>(null);
  const { data: list, isLoading } = useDatasets();
  const { data: detail, isFetching } = useDataset(justUploaded ? null : selected);
  const navigate = useNavigate();
  const shown = justUploaded ?? detail;

  return (
    <div>
      <PageHeader
        eyebrow="Ingestion · Phase 1 basic"
        title="Dataset ingestion"
        description="Upload raw sensor exports. CIRCUIT stores the original file, fingerprints it, registers version 1 and runs basic quality checks. Resampling, schema mapping and alignment arrive in Phase 2."
      />
      <div className="grid gap-6 xl:grid-cols-[1.1fr_1fr]">
        <div className="space-y-6">
          <UploadForm onDone={(d) => navigate(`/datasets/${d.dataset.id}`)} />
          <section className="panel p-6" data-testid="dataset-list">
            <h2 className="mb-4 text-[15px] font-medium text-fg">Registered datasets</h2>
            {isLoading ? <LoadingSkeleton variant="table" /> : !list?.items.length ? <EmptyState title="No datasets yet" /> : (
              <ul className="space-y-1.5">
                {list.items.map((ds) => (
                  <li key={ds.id}>
                    <button
                      type="button"
                      onClick={() => { setJustUploaded(null); setSelected(ds.id); }}
                      data-testid={`dataset-row-${ds.id}`}
                      className={cn("flex w-full items-center gap-3 rounded-md border px-3 py-2.5 text-left transition-colors hover:bg-elevated",
                        selected === ds.id ? "border-fg/50 bg-elevated" : "border-line-soft")}
                    >
                      <span className="num w-40 shrink-0 truncate text-[11.5px] text-fg2">{ds.id}</span>
                      <span className="flex-1 truncate text-[13px] text-fg">{ds.name}</span>
                      <OriginTag kind={originKindFor(ds.origin)} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
        <section className="panel h-fit p-6 xl:sticky xl:top-20">
          <div className="mb-5 flex items-center justify-between gap-3">
            <h2 className="text-[15px] font-medium text-fg">Quality report</h2>
            {justUploaded && <span className="flex items-center gap-1.5 text-[12px] text-ok" data-testid="upload-success"><CheckCircle2 className="h-3.5 w-3.5" /> Stored as {justUploaded.dataset.id}</span>}
            {shown && (
              <Link to={`/datasets/${shown.dataset.id}`} data-testid="open-dataset-analysis" className="group flex items-center gap-1.5 text-[12.5px] text-fg hover:text-white">
                Open analysis <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
              </Link>
            )}
          </div>
          {isFetching && !shown ? <Skeleton className="h-80" /> : shown ? <QualityReport detail={shown} /> : (
            <EmptyState title="Select or upload a dataset" description="The profile for the selected dataset version appears here." />
          )}
        </section>
      </div>
    </div>
  );
}
