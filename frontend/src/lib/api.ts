import type {
  ApiErrorBody, Asset, AssetSeries, CaseDetail, CaseSummary, DashboardSummary, DatasetDetail, EvidenceItem, Health,
  InvestigationReport, MaintenanceEvent, ModuleStatus, Page, PublicConfig, SensorDataset, AnomalyInterval,
  DatasetSeries, DetectionRequest, DetectionRun, DetectionRunDetail, RcaAnalysis, RcaRequest, ResolvedRecord,
  AgentReview, CfRequest, CfResult, CfScenario,
} from "./types";

const BACKEND = (import.meta.env.REACT_APP_BACKEND_URL || "").replace(/\/$/, "");
export const API_BASE = `${BACKEND}/api`;

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details?: unknown) {
    super(message);
  }
}

function toError(status: number, body: unknown): ApiError {
  const b = body as Partial<ApiErrorBody> | null;
  if (b?.error) return new ApiError(status, b.error.code, b.error.message, b.error.details);
  return new ApiError(status, `http_${status}`, `Request failed with status ${status}`);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, init);
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the CIRCUIT API. Is the backend running?");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw toError(res.status, body);
  return body as T;
}

const qs = (params: Record<string, string | number | undefined | null>) => {
  const p = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return p.length ? `?${new URLSearchParams(p.map(([k, v]) => [k, String(v)])).toString()}` : "";
};

function uploadDataset(form: FormData, onProgress?: (pct: number) => void): Promise<DatasetDetail> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/ingestion/datasets`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(Math.round((e.loaded / e.total) * 100));
    xhr.onerror = () => reject(new ApiError(0, "network_error", "Upload failed: network error"));
    xhr.onload = () => {
      let body: unknown = null;
      try { body = JSON.parse(xhr.responseText); } catch { /* non-JSON */ }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as DatasetDetail);
      else reject(toError(xhr.status, body));
    };
    xhr.send(form);
  });
}

export const api = {
  health: () => request<Health>("/health"),
  config: () => request<PublicConfig>("/system/config"),
  modules: () => request<ModuleStatus[]>("/system/modules"),
  reloadSeed: () => request<{ status: string; version: string }>("/system/seed/reload", { method: "POST" }),
  dashboard: () => request<DashboardSummary>("/dashboard/summary"),
  assets: (p: { status?: string; q?: string } = {}) => request<Page<Asset>>(`/assets${qs(p)}`),
  asset: (id: string) => request<Asset>(`/assets/${encodeURIComponent(id)}`),
  series: (id: string, p: { sensors?: string; max_points?: number } = {}) =>
    request<AssetSeries>(`/assets/${encodeURIComponent(id)}/series${qs(p)}`),
  maintenance: (id: string) => request<Page<MaintenanceEvent>>(`/assets/${encodeURIComponent(id)}/maintenance`),
  datasets: (assetId?: string) => request<Page<SensorDataset>>(`/ingestion/datasets${qs({ asset_id: assetId })}`),
  dataset: (id: string) => request<DatasetDetail>(`/ingestion/datasets/${encodeURIComponent(id)}`),
  uploadDataset,
  cases: (status?: string) => request<Page<CaseSummary>>(`/investigations${qs({ status })}`),
  caseDetail: (id: string) => request<CaseDetail>(`/investigations/${encodeURIComponent(id)}`),
  evidence: (id: string) => request<EvidenceItem>(`/evidence/${encodeURIComponent(id)}`),
  intervals: (p: { case_id?: string; asset_id?: string; label?: string } = {}) =>
    request<Page<AnomalyInterval>>(`/anomaly/intervals${qs(p)}`),
  reports: () => request<Page<InvestigationReport>>("/reports"),
  datasetSeries: (id: string, version?: number) =>
    request<DatasetSeries>(`/ingestion/datasets/${encodeURIComponent(id)}/series${qs({ version })}`),
  runDetection: (body: DetectionRequest) =>
    request<DetectionRunDetail>("/anomaly/runs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  runs: (p: { dataset_id?: string; case_id?: string } = {}) => request<Page<DetectionRun>>(`/anomaly/runs${qs(p)}`),
  run: (id: string) => request<DetectionRunDetail>(`/anomaly/runs/${encodeURIComponent(id)}`),
  runRca: (body: RcaRequest) =>
    request<RcaAnalysis>("/rca/analyses", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  rcaAnalyses: (p: { case_id?: string; run_id?: string }) => request<Page<RcaAnalysis>>(`/rca/analyses${qs({ ...p, limit: 10 })}`),
  record: (id: string) => request<ResolvedRecord>(`/rca/records/${encodeURIComponent(id)}`),
  reviews: (p: { analysis_id: string; role: string }) => request<Page<AgentReview>>(`/agents/reviews${qs(p)}`),
  createReview: (body: { analysis_id: string; role: string; mode: string }) =>
    request<AgentReview>("/agents/reviews", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  evaluateCf: (body: CfRequest) =>
    request<CfResult>("/counterfactual/evaluate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  scenarios: (case_id: string) => request<Page<CfScenario>>(`/counterfactual/scenarios${qs({ case_id })}`),
  saveScenario: (body: CfRequest & { name: string }) =>
    request<CfScenario>("/counterfactual/scenarios", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  archiveScenario: (id: string) => request<void>(`/counterfactual/scenarios/${encodeURIComponent(id)}`, { method: "DELETE" }),
};
