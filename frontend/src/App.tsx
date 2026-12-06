import { lazy, Suspense, useEffect } from "react";
import { MotionConfig } from "framer-motion";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { useUI } from "@/store/ui";
import Landing from "@/pages/Landing";

const pages = {
  Dashboard: () => import("@/pages/Dashboard"),
  Assets: () => import("@/pages/Assets"),
  AssetDetail: () => import("@/pages/AssetDetail"),
  Upload: () => import("@/pages/Upload"),
  DatasetDetail: () => import("@/pages/DatasetDetail"),
  Investigations: () => import("@/pages/Investigations"),
  InvestigationWorkspace: () => import("@/pages/InvestigationWorkspace"),
  CaseModules: () => import("@/pages/CaseModules"),
  Benchmark: () => import("@/pages/Benchmark"),
  Reports: () => import("@/pages/Reports"),
  Settings: () => import("@/pages/Settings"),
  NotFound: () => import("@/pages/NotFound"),
};
const Dashboard = lazy(pages.Dashboard);
const Assets = lazy(pages.Assets);
const AssetDetail = lazy(pages.AssetDetail);
const Upload = lazy(pages.Upload);
const DatasetDetail = lazy(pages.DatasetDetail);
const Investigations = lazy(pages.Investigations);
const InvestigationWorkspace = lazy(pages.InvestigationWorkspace);
const CounterfactualPage = lazy(() => pages.CaseModules().then((m) => ({ default: m.CounterfactualPage })));
const ReplayPage = lazy(() => pages.CaseModules().then((m) => ({ default: m.ReplayPage })));
const LedgerPage = lazy(() => pages.CaseModules().then((m) => ({ default: m.LedgerPage })));
const Benchmark = lazy(pages.Benchmark);
const Reports = lazy(pages.Reports);
const Settings = lazy(pages.Settings);
const NotFound = lazy(pages.NotFound);

export default function App() {
  const motionPref = useUI((s) => s.motionPref);
  useEffect(() => {
    const t = setTimeout(() => Object.values(pages).forEach((p) => p().catch(() => undefined)), 1500);
    return () => clearTimeout(t);
  }, []);
  return (
    <MotionConfig reducedMotion={motionPref === "reduced" ? "always" : "user"}>
      <Suspense fallback={null}>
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
      </Suspense>
    </MotionConfig>
  );
}
