import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div className={cn("relative overflow-hidden rounded-md bg-card", className)} aria-hidden>
      <div className="absolute inset-0 -translate-x-full animate-shimmer bg-gradient-to-r from-transparent via-white/[0.04] to-transparent" />
    </div>
  );
}

export function LoadingSkeleton({ variant = "page" }: { variant?: "page" | "cards" | "table" | "panel" }) {
  if (variant === "cards") {
    return (
      <div data-testid="loading-skeleton" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-72" />)}
      </div>
    );
  }
  if (variant === "table") {
    return (
      <div data-testid="loading-skeleton" className="space-y-2">
        {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-11" />)}
      </div>
    );
  }
  if (variant === "panel") return <Skeleton className="h-64 w-full" />;
  return (
    <div data-testid="loading-skeleton" className="space-y-6" role="status" aria-label="Loading">
      <Skeleton className="h-10 w-72" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-32" />)}
      </div>
      <Skeleton className="h-80" />
    </div>
  );
}
