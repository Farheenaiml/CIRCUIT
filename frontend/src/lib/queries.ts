import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./api";
import type { DetectionRequest, InvestigationCreate, RcaRequest } from "./types";

export const qk = {
  health: ["health"] as const,
  config: ["config"] as const,
  modules: ["modules"] as const,
  dashboard: ["dashboard"] as const,
  assets: (p: object) => ["assets", p] as const,
  asset: (id: string) => ["asset", id] as const,
  series: (id: string, p: object) => ["series", id, p] as const,
  maintenance: (id: string) => ["maintenance", id] as const,
  datasets: (assetId?: string) => ["datasets", assetId ?? "all"] as const,
  dataset: (id: string) => ["dataset", id] as const,
  cases: (status?: string) => ["cases", status ?? "all"] as const,
  caseDetail: (id: string) => ["case", id] as const,
  reports: ["reports"] as const,
};

export const useHealth = () => useQuery({ queryKey: qk.health, queryFn: api.health, refetchInterval: 30_000, retry: 0 });
export const useConfig = () => useQuery({ queryKey: qk.config, queryFn: api.config });
export const useModules = () => useQuery({ queryKey: qk.modules, queryFn: api.modules, staleTime: Infinity });
export const useDashboard = () => useQuery({ queryKey: qk.dashboard, queryFn: api.dashboard });
export const useAssets = (p: { status?: string; q?: string } = {}) => useQuery({ queryKey: qk.assets(p), queryFn: () => api.assets(p) });
export const useAsset = (id: string) => useQuery({ queryKey: qk.asset(id), queryFn: () => api.asset(id), enabled: !!id });
export const useSeries = (id: string | undefined, p: { sensors?: string; max_points?: number } = {}) =>
  useQuery({ queryKey: qk.series(id ?? "", p), queryFn: () => api.series(id!, p), enabled: !!id });
export const useMaintenance = (id: string) => useQuery({ queryKey: qk.maintenance(id), queryFn: () => api.maintenance(id) });
export const useDatasets = (assetId?: string) => useQuery({ queryKey: qk.datasets(assetId), queryFn: () => api.datasets(assetId) });
export const useDataset = (id: string | null) =>
  useQuery({ queryKey: qk.dataset(id ?? ""), queryFn: () => api.dataset(id!), enabled: !!id });
export const useCases = (status?: string) => useQuery({ queryKey: qk.cases(status), queryFn: () => api.cases(status) });
export const useCaseDetail = (id: string) => useQuery({ queryKey: qk.caseDetail(id), queryFn: () => api.caseDetail(id), enabled: !!id });
export function useCreateInvestigation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: InvestigationCreate) => api.createInvestigation(body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["cases"] });
      qc.invalidateQueries({ queryKey: qk.dashboard });
    },
  });
}
export const useReports = () => useQuery({ queryKey: qk.reports, queryFn: api.reports });
export const useGenerateReport = () => {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.generateReport, onSuccess: () => qc.invalidateQueries({ queryKey: qk.reports }) });
};
export const useDatasetSeries = (id: string | undefined, version?: number) =>
  useQuery({ queryKey: ["dataset-series", id, version ?? "latest"], queryFn: () => api.datasetSeries(id!, version), enabled: !!id });
export const useRuns = (p: { dataset_id?: string; case_id?: string }) =>
  useQuery({ queryKey: ["runs", p], queryFn: () => api.runs(p), enabled: !!(p.dataset_id || p.case_id) });
export const useRun = (id: string | null | undefined) =>
  useQuery({ queryKey: ["run", id], queryFn: () => api.run(id!), enabled: !!id, staleTime: Infinity });

export const useRcaAnalyses = (p: { case_id?: string; run_id?: string }) =>
  useQuery({ queryKey: ["rca", p], queryFn: () => api.rcaAnalyses(p), enabled: !!(p.case_id || p.run_id) });
export const useRecord = (id: string | null) =>
  useQuery({ queryKey: ["record", id], queryFn: () => api.record(id!), enabled: !!id, staleTime: 60_000 });

export function useRunRca() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: RcaRequest) => api.runRca(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["rca"] }),
  });
}

export const useReviews = (analysisId: string | undefined, role: string) =>
  useQuery({ queryKey: ["reviews", analysisId, role], queryFn: () => api.reviews({ analysis_id: analysisId!, role }), enabled: !!analysisId });
export function useCreateReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.createReview,
    onSuccess: (r) => qc.invalidateQueries({ queryKey: ["reviews", r.analysis_id, r.role] }),
  });
}
export const useScenarios = (caseId: string) => useQuery({ queryKey: ["scenarios", caseId], queryFn: () => api.scenarios(caseId) });
export const useEvaluateCf = () => useMutation({ mutationFn: api.evaluateCf });
export function useSaveScenario() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.saveScenario, onSuccess: () => qc.invalidateQueries({ queryKey: ["scenarios"] }) });
}
export function useArchiveScenario() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.archiveScenario, onSuccess: () => qc.invalidateQueries({ queryKey: ["scenarios"] }) });
}

export const useLedger = (caseId: string) =>
  useQuery({ queryKey: ["ledger", caseId], queryFn: () => api.ledger(caseId), enabled: !!caseId, refetchOnWindowFocus: false });
export const useSealLedger = (caseId: string) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.sealLedger(caseId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ledger", caseId] }),
  });
};
export const useReplay = (caseId: string) =>
  useQuery({ queryKey: ["replay", caseId], queryFn: () => api.replay(caseId), enabled: !!caseId, staleTime: Infinity });
export const useReplayRca = () =>
  useMutation({ mutationFn: ({ caseId, t, analysisId }: { caseId: string; t: string; analysisId?: string }) => api.replayRca(caseId, t, analysisId) });
export const useStability = () => useMutation({ mutationFn: api.stability });
export const useRunBenchmark = () => useMutation({ mutationFn: api.runBenchmark });

export function useRunDetection() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: DetectionRequest) => api.runDetection(body),
    onSuccess: (d) => {
      qc.setQueryData(["run", d.run.id], d);
      qc.invalidateQueries({ queryKey: ["runs"] });
    },
  });
}

export function useUploadDataset(onProgress: (pct: number) => void) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (form: FormData) => api.uploadDataset(form, onProgress),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["datasets"] });
      qc.invalidateQueries({ queryKey: ["dataset"] });
      qc.invalidateQueries({ queryKey: ["dataset-series"] });
    },
  });
}

export function useReloadSeed() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.reloadSeed, onSuccess: () => qc.invalidateQueries() });
}
