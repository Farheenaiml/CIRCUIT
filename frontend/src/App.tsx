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

export default function App() {
  const motionPref = useUI((s) => s.motionPref);
  return (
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
    </MotionConfig>
  );
}
