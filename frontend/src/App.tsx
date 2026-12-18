import { Component, type ErrorInfo, type ReactNode } from "react";
import { MotionConfig } from "framer-motion";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { useUI } from "@/store/ui";
import Landing from "@/pages/Landing";
import Dashboard from "@/pages/Dashboard";
import Assets from "@/pages/Assets";
import AssetDetail from "@/pages/AssetDetail";
import Upload from "@/pages/Upload";
import DatasetDetail from "@/pages/DatasetDetail";
import Investigations from "@/pages/Investigations";
import InvestigationWorkspace from "@/pages/InvestigationWorkspace";
import { CounterfactualPage, LedgerPage, ReplayPage } from "@/pages/CaseModules";
import Benchmark from "@/pages/Benchmark";
import Reports from "@/pages/Reports";
import Settings from "@/pages/Settings";
import NotFound from "@/pages/NotFound";
import { ScreenAssistant } from "@/components/assistant/ScreenAssistant";
import { AuthGate } from "@/components/auth/AuthGate";

class AppErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("CIRCUIT route crashed", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <main data-testid="app-error" className="flex min-h-screen items-center justify-center bg-bg p-6">
        <div className="panel max-w-lg p-6">
          <h1 className="text-[18px] font-semibold text-fg">CIRCUIT could not render this page</h1>
          <p className="mt-2 text-[13px] text-fg2">{this.state.error.message}</p>
          <button
            type="button"
            className="mt-5 h-9 rounded-md border border-line px-3 text-[12.5px] text-fg"
            onClick={() => window.location.reload()}
          >
            Reload application
          </button>
        </div>
      </main>
    );
  }
}

export default function App() {
  const motionPref = useUI((s) => s.motionPref);
  return (
    <AuthGate>
      <AppErrorBoundary>
        <MotionConfig reducedMotion={motionPref === "reduced" ? "always" : "user"}>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route element={<AppShell />}>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/assets" element={<Assets />} />
              <Route path="/assets/:id" element={<AssetDetail />} />
              <Route path="/upload" element={<Upload />} />
              <Route path="/datasets" element={<Navigate to="/upload" replace />} />
              <Route path="/datasets/:id" element={<DatasetDetail />} />
              <Route path="/investigations" element={<Investigations />} />
              <Route path="/investigations/:id" element={<InvestigationWorkspace />} />
              <Route path="/investigations/:id/counterfactual" element={<CounterfactualPage />} />
              <Route path="/investigations/:id/replay" element={<ReplayPage />} />
              <Route path="/investigations/:id/ledger" element={<LedgerPage />} />
              <Route path="/benchmark" element={<Benchmark />} />
              <Route path="/reports" element={<Reports />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
          <ScreenAssistant />
        </MotionConfig>
      </AppErrorBoundary>
    </AuthGate>
  );
}
