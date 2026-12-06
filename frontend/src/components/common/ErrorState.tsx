import { AlertTriangle, RotateCw } from "lucide-react";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";

export function ErrorState({ error, onRetry, title = "Something went wrong" }: { error: unknown; onRetry?: () => void; title?: string }) {
  const apiErr = error instanceof ApiError ? error : null;
  const message = apiErr?.message ?? (error instanceof Error ? error.message : "Unknown error");
  return (
    <div role="alert" data-testid="error-state" className="flex flex-col items-start gap-4 rounded-lg border border-crit/30 bg-crit-bg/60 p-6">
      <div className="flex items-center gap-2 text-crit">
        <AlertTriangle className="h-4 w-4" />
        <h3 className="text-[15px] font-medium">{title}</h3>
      </div>
      <p className="text-[13px] text-fg2">{message}</p>
      {apiErr && <code className="num rounded-sm bg-bg/60 px-2 py-1 text-[11px] text-muted">{apiErr.code} · HTTP {apiErr.status}</code>}
      {onRetry && (
        <Button size="sm" variant="secondary" onClick={onRetry} data-testid="error-retry-button">
          <RotateCw /> Retry
        </Button>
      )}
    </div>
  );
}
