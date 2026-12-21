import type {
  ApiErrorBody, Asset, AssetSeries, CaseDetail, CaseSummary, DashboardSummary, DatasetDetail, EvidenceItem, Health,
  InvestigationReport, MaintenanceEvent, ModuleStatus, Page, PublicConfig, SensorDataset, AnomalyInterval,
  DatasetSeries, DetectionRequest, DetectionRun, DetectionRunDetail, RcaAnalysis, RcaRequest, ResolvedRecord,
  AgentReview, CfRequest, CfResult, CfScenario, LedgerResponse, ReplayBundle, StabilityRequest, StabilityResult,
  BenchmarkRequest, BenchmarkResponse, ChatResponse, ChatTurn, InvestigationCreate,
} from "./types";

const configuredBackend = (import.meta.env.REACT_APP_BACKEND_URL || "").replace(/\/$/, "");
const isEmergentPreview = typeof window !== "undefined"
  && window.location.hostname.endsWith(".preview.emergentagent.com");
const BACKEND = isEmergentPreview ? "" : configuredBackend;
export const API_BASE = `${BACKEND}/api`;
export const AUTH_EXPIRED_EVENT = "circuit:auth-expired";
const AUTH_TOKEN_KEY = "circuit_access_token";
const AUTH_MODE_KEY = "circuit_auth_mode";

export type AuthMode = "account" | "demo";

export function getAuthToken(): string | null {
  return window.sessionStorage.getItem(AUTH_TOKEN_KEY);
}

export function getAuthMode(): AuthMode | null {
  const mode = window.sessionStorage.getItem(AUTH_MODE_KEY);
  return mode === "account" || mode === "demo" ? mode : null;
}

export function signOut(): void {
  if (!getAuthToken()) return;
  window.sessionStorage.removeItem(AUTH_TOKEN_KEY);
  window.sessionStorage.removeItem(AUTH_MODE_KEY);
  window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
}

function expireSession(): void {
  if (!getAuthToken()) return;
  window.sessionStorage.removeItem(AUTH_TOKEN_KEY);
  window.sessionStorage.removeItem(AUTH_MODE_KEY);
  window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
}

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

async function request<T>(path: string, init?: RequestInit, timeoutMs = 30_000, authenticate = true): Promise<T> {
  const method = (init?.method || "GET").toUpperCase();
  if (authenticate && getAuthMode() === "demo" && !["GET", "HEAD", "OPTIONS"].includes(method)) {
    throw new ApiError(403, "demo_read_only", "Demo mode is read-only. Create an account to make changes.");
  }
  let res: Response;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  const headers = new Headers(init?.headers);
  const token = authenticate ? getAuthToken() : null;
  if (token) headers.set("Authorization", `Bearer ${token}`);
  try {
    res = await fetch(`${API_BASE}${path}`, { ...init, headers, signal: ctrl.signal });
  } catch {
    throw ctrl.signal.aborted
      ? new ApiError(0, "timeout", "The CIRCUIT API took too long to respond. Please retry.")
      : new ApiError(0, "network_error", "Cannot reach the CIRCUIT API. Is the backend running?");
  } finally {
    clearTimeout(timer);
  }
  const body = await res.json().catch(() => null);
  if (res.status === 401 && path !== "/auth/login") expireSession();
  if (!res.ok) throw toError(res.status, body);
  return body as T;
}

const qs = (params: Record<string, string | number | undefined | null>) => {
  const p = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return p.length ? `?${new URLSearchParams(p.map(([k, v]) => [k, String(v)])).toString()}` : "";
};

function uploadDataset(form: FormData, onProgress?: (pct: number) => void): Promise<DatasetDetail> {
  return new Promise((resolve, reject) => {
    if (getAuthMode() === "demo") {
      reject(new ApiError(403, "demo_read_only", "Demo mode is read-only. Create an account to upload data."));
      return;
    }
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/ingestion/datasets`);
    const token = getAuthToken();
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(Math.round((e.loaded / e.total) * 100));
    xhr.timeout = 300_000;
    xhr.ontimeout = () => reject(new ApiError(0, "timeout", "Upload timed out. Please retry."));
    xhr.onerror = () => reject(new ApiError(0, "network_error", "Upload failed: network error"));
    xhr.onload = () => {
      let body: unknown = null;
      try { body = JSON.parse(xhr.responseText); } catch { /* non-JSON */ }
      if (xhr.status === 401) expireSession();
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as DatasetDetail);
      else reject(toError(xhr.status, body));
    };
    xhr.send(form);
  });
}

export async function downloadReport(reportId: string, format: "json" | "pdf" = "json"): Promise<void> {
  const headers = new Headers();
  const token = getAuthToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(
    `${API_BASE}/reports/${encodeURIComponent(reportId)}/download?format=${format}`,
    { headers },
  );
  if (response.status === 401) expireSession();
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw toError(response.status, body);
  }

  const blobUrl = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = `circuit-report-${reportId}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 0);
}

export const api = {
  authStatus: () => request<{ enabled: boolean; demo_available: boolean }>("/auth/status", undefined, 120_000, false),
  currentUser: () => request<{ email: string | null; mode: AuthMode }>("/auth/me"),
  login: async (email: string, password: string) => {
    const result = await request<{ access_token: string; token_type: string; expires_in: number; mode: AuthMode }>(
      "/auth/login",
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) },
      30_000,
      false,
    );
    window.sessionStorage.setItem(AUTH_TOKEN_KEY, result.access_token);
    window.sessionStorage.setItem(AUTH_MODE_KEY, result.mode);
    return result;
  },
  signUp: async (email: string, password: string) => {
    const result = await request<{ access_token: string; token_type: string; expires_in: number; mode: AuthMode }>(
      "/auth/signup",
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) },
      120_000,
      false,
    );
    window.sessionStorage.setItem(AUTH_TOKEN_KEY, result.access_token);
    window.sessionStorage.setItem(AUTH_MODE_KEY, result.mode);
    return result;
  },
  continueWithDemo: async () => {
    const result = await request<{ access_token: string; token_type: string; expires_in: number; mode: AuthMode }>(
      "/auth/demo",
      { method: "POST" },
      30_000,
      false,
    );
    window.sessionStorage.setItem(AUTH_TOKEN_KEY, result.access_token);
    window.sessionStorage.setItem(AUTH_MODE_KEY, result.mode);
    return result;
  },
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
  createInvestigation: (body: InvestigationCreate) =>
    request<CaseDetail>("/investigations", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  caseDetail: (id: string) => request<CaseDetail>(`/investigations/${encodeURIComponent(id)}`),
  evidence: (id: string) => request<EvidenceItem>(`/evidence/${encodeURIComponent(id)}`),
  intervals: (p: { case_id?: string; asset_id?: string; label?: string } = {}) =>
    request<Page<AnomalyInterval>>(`/anomaly/intervals${qs(p)}`),
  reports: () => request<Page<InvestigationReport>>("/reports"),
  generateReport: (case_id: string) =>
    request<InvestigationReport>("/reports", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ case_id }) }),
  replayRca: (caseId: string, t: string, analysisId?: string) =>
    request<RcaAnalysis>(`/replay/${encodeURIComponent(caseId)}/rca${qs({ t, analysis_id: analysisId })}`, undefined, 120_000),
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
    request<AgentReview>("/agents/reviews", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }, 180_000),
  chat: (body: { message: string; history: ChatTurn[]; page_path: string; screen_context: string }) =>
    request<ChatResponse>("/assistant/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }, 65_000),
  evaluateCf: (body: CfRequest) =>
    request<CfResult>("/counterfactual/evaluate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  scenarios: (case_id: string) => request<Page<CfScenario>>(`/counterfactual/scenarios${qs({ case_id })}`),
  saveScenario: (body: CfRequest & { name: string }) =>
    request<CfScenario>("/counterfactual/scenarios", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  archiveScenario: (id: string) => request<void>(`/counterfactual/scenarios/${encodeURIComponent(id)}`, { method: "DELETE" }),
  ledger: (caseId: string) => request<LedgerResponse>(`/ledger/${encodeURIComponent(caseId)}`),
  sealLedger: (caseId: string) =>
    request<LedgerResponse>(`/ledger/${encodeURIComponent(caseId)}/seal`, { method: "POST" }),
  replay: (caseId: string) => request<ReplayBundle>(`/replay/${encodeURIComponent(caseId)}`),
  stability: (body: StabilityRequest) =>
    request<StabilityResult>("/stability/evaluate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }, 120_000),
  runBenchmark: (body: BenchmarkRequest) =>
    request<BenchmarkResponse>("/benchmark/evaluate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }, 120_000),
};
