import { useState } from "react";
import { motion } from "framer-motion";
import { Search } from "lucide-react";
import { useAssets } from "@/lib/queries";
import { stagger } from "@/lib/motion";
import { cn } from "@/lib/utils";
import { PageHeader } from "@/components/common/PageHeader";
import { AssetCard } from "@/components/common/AssetCard";
import { LoadingSkeleton } from "@/components/common/LoadingSkeleton";
import { ErrorState } from "@/components/common/ErrorState";
import { EmptyState } from "@/components/common/EmptyState";
import { OriginTag } from "@/components/common/OriginTag";

const FILTERS = [
  { id: "", label: "All" }, { id: "critical", label: "Critical" }, { id: "attention", label: "Attention" },
  { id: "operational", label: "Operational" }, { id: "offline", label: "Offline" },
];

export default function Assets() {
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const { data, isLoading, error, refetch } = useAssets({ status: status || undefined, q: q || undefined });

  return (
    <div>
      <PageHeader
        eyebrow={<span className="flex items-center gap-2">Asset registry <OriginTag kind="synthetic" /></span>}
        title="Assets"
        description="Rotating equipment and process assets under monitoring at the demonstration site."
      />
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div role="radiogroup" aria-label="Filter by status" className="flex flex-wrap items-center gap-1 rounded-md border border-line bg-surface p-1">
          {FILTERS.map((f) => (
            <button
              key={f.id || "all"}
              role="radio"
              aria-checked={status === f.id}
              onClick={() => setStatus(f.id)}
              data-testid={`asset-filter-${f.id || "all"}`}
              className={cn("relative rounded-[5px] px-3 py-1.5 text-[12.5px] transition-colors", status === f.id ? "text-fg" : "text-muted hover:text-fg2")}
            >
              {status === f.id && <motion.span layoutId="asset-filter" className="absolute inset-0 rounded-[5px] bg-elevated" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
              <span className="relative">{f.label}</span>
            </button>
          ))}
        </div>
        <label className="flex h-9 w-full items-center gap-2 rounded-md border border-line bg-surface px-3 text-[13px] focus-within:border-fg2/50 sm:w-72">
          <Search className="h-3.5 w-3.5 text-muted" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name or tag" data-testid="asset-search-input" className="w-full bg-transparent text-fg outline-none placeholder:text-muted" />
        </label>
      </div>
      {isLoading ? <LoadingSkeleton variant="cards" /> : error ? <ErrorState error={error} onRetry={() => refetch()} /> : !data?.items.length ? (
        <EmptyState title="No assets match" description="Try a different status filter or search term." />
      ) : (
        <motion.div variants={stagger(0.05)} initial="hidden" animate="show" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" data-testid="asset-grid">
          {data.items.map((a) => <AssetCard key={a.id} asset={a} />)}
        </motion.div>
      )}
    </div>
  );
}
