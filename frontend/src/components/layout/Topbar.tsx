import { Fragment } from "react";
import { Link, useLocation } from "react-router-dom";
import { ChevronRight, Search } from "lucide-react";
import { useHealth } from "@/lib/queries";
import { useUI } from "@/store/ui";
import { cn } from "@/lib/utils";
import { OriginTag } from "@/components/common/OriginTag";

const LABELS: Record<string, string> = {
  dashboard: "Dashboard", assets: "Assets", upload: "Ingestion", investigations: "Investigations", benchmark: "Fault Injection Lab",
  reports: "Reports", settings: "Settings", counterfactual: "Counterfactual", replay: "Replay", ledger: "Ledger", datasets: "Datasets",
};

function Breadcrumbs() {
  const parts = useLocation().pathname.split("/").filter(Boolean);
  return (
    <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-[13px]">
      {parts.map((p, i) => {
        const to = `/${parts.slice(0, i + 1).join("/")}`;
        const last = i === parts.length - 1;
        const label = LABELS[p] ?? decodeURIComponent(p);
        return (
          <Fragment key={to}>
            {i > 0 && <ChevronRight className="h-3.5 w-3.5 shrink-0 text-muted" />}
            {last ? (
              <span className={cn("truncate text-fg", !LABELS[p] && "num text-[12px]")}>{label}</span>
            ) : (
              <Link to={to} className={cn("truncate text-muted hover:text-fg", !LABELS[p] && "num text-[12px]")}>{label}</Link>
            )}
          </Fragment>
        );
      })}
    </nav>
  );
}

export function Topbar() {
  const setOpen = useUI((s) => s.setCommandOpen);
  const { data, isError } = useHealth();
  const ok = data?.status === "ok" && !isError;
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-line bg-bg/95 px-6">
      <Breadcrumbs />
      <div className="flex items-center gap-3">
        <span className="hidden items-center gap-2 text-[12px] text-muted md:flex" title="Data shown is generated seed data" data-testid="topbar-demo-indicator">
          <OriginTag kind="synthetic" /> seeded demo data
        </span>
        <span className="flex items-center gap-1.5 font-mono text-[11px] text-muted" data-testid="api-status-indicator">
          <span className={cn("h-1.5 w-1.5 rounded-full", ok ? "bg-ok" : data || isError ? "bg-crit" : "bg-muted")} />
          API {ok ? "online" : isError ? "offline" : "…"}
        </span>
        <button
          type="button"
          onClick={() => setOpen(true)}
          data-testid="command-palette-trigger"
          className="flex h-8 items-center gap-2 rounded-md border border-line bg-surface px-2.5 text-[12.5px] text-muted transition-colors hover:border-fg2/40 hover:text-fg"
        >
          <Search className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Search or jump to…</span>
          <kbd className="num rounded-sm border border-line bg-card px-1.5 text-[10px] text-fg2">⌘K</kbd>
        </button>
      </div>
    </header>
  );
}
