import { Suspense, useEffect } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { pageTransition } from "@/lib/motion";
import { useUI } from "@/store/ui";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { CommandPalette } from "./CommandPalette";
import { LoadingSkeleton } from "@/components/common/LoadingSkeleton";
import { RouteErrorBoundary } from "@/components/common/RouteErrorBoundary";

export function AppShell() {
  const location = useLocation();
  const collapsed = useUI((s) => s.sidebarCollapsed);
  const toggle = useUI((s) => s.toggleSidebar);
  const fullBleed = /^\/investigations\/[^/]+$/.test(location.pathname);

  useEffect(() => {
    if (window.innerWidth < 1100 && !collapsed) {
      toggle();
    }
    // collapse once on narrow screens at mount
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  return (
    <div className="flex min-h-screen bg-bg">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-fg focus:px-3 focus:py-2 focus:text-bg">Skip to content</a>
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar />
        <AnimatePresence mode="wait">
          <motion.main
            id="main"
            key={location.pathname}
            {...pageTransition}
            className={fullBleed ? "min-w-0 flex-1" : "mx-auto w-full min-w-0 max-w-[1440px] flex-1 px-6 py-8 lg:px-10 lg:py-10"}
          >
            <RouteErrorBoundary key={location.pathname}><Suspense fallback={<LoadingSkeleton />}><Outlet /></Suspense></RouteErrorBoundary>
          </motion.main>
        </AnimatePresence>
      </div>
      <CommandPalette />
    </div>
  );
}
