// Mirrors backend Pydantic contracts in backend/app/contracts. Keep in sync (see /api/openapi.json).
export type DataOrigin = "synthetic_seed" | "uploaded" | "computed";
export type AssetStatus = "operational" | "attention" | "critical" | "offline";
export type CaseStatus = "draft" | "open" | "in_review" | "closed";
export type Polarity = "supports" | "contradicts" | "neutral";
export type EvidenceKind =
  | "sensor_anomaly" | "maintenance_record" | "alarm_event" | "operator_log" | "inspection_finding" | "spec_reference";

export interface Page<T> { items: T[]; total: number }

export interface Provenance { source: string; generator: string; seed: number | null; generated_at: string; notes: string | null }

export interface ApiErrorBody { error: { code: string; message: string; details: unknown; request_id: string } }
export interface ChatTurn { role: "user" | "assistant"; content: string }
export interface ChatResponse { answer: string; model: string }
export interface InvestigationCreate {
  dataset_id: string; title: string; summary: string; severity: "low" | "medium" | "high" | "critical";
  downtime_start?: string; candidate_causes: string[];
}

export interface ModuleStatus {
  module: string; title: string; phase: number; status: "implemented" | "partial" | "planned"; description: string; endpoints: string[];
}

export interface SensorChannel { key: string; name: string; unit: string; normal_min: number; normal_max: number }

export interface Asset {
  id: string; tag: string; name: string; asset_type: string; site: string; area: string; manufacturer: string; model: string;
  serial_number: string; commissioned: string; rated_power_kw: number; status: AssetStatus; criticality: "A" | "B" | "C";
  image_key: string; description: string; specs: Record<string, string>; sensors: SensorChannel[]; open_case_ids: string[];
  synthetic: boolean; provenance: Provenance;
}

export interface AssetSeries {
  asset_id: string; dataset_id: string; origin: DataOrigin; timestamps: string[]; downsample_step: number;
  channels: { sensor_key: string; unit: string; values: (number | null)[] }[];
}

export interface MaintenanceEvent {
  id: string; asset_id: string; performed_at: string; work_order: string;
  event_type: "preventive" | "corrective" | "inspection" | "lubrication" | "replacement";
  description: string; technician: string; parts: string[]; synthetic: boolean; provenance: Provenance;
}

export interface SensorDataset {
  id: string; asset_id: string | null; name: string; origin: DataOrigin; current_version: number; created_at: string;
  synthetic: boolean; provenance: Provenance;
}

export interface DatasetVersion {
  id: string; dataset_id: string; version: number; original_filename: string; file_path: string; file_size_bytes: number;
  sha256: string; row_count: number; columns: string[]; time_start: string | null; time_end: string | null; created_at: string;
}

export interface QualityCheck { name: string; status: "pass" | "warn" | "fail"; detail: string }

export interface DataQualityReport {
  id: string; dataset_version_id: string; computed: boolean; method: string; timestamp_column: string | null;
  numeric_columns: string[]; missing_by_column: Record<string, number>; duplicate_timestamps: number;
  median_interval_seconds: number | null; checks: QualityCheck[]; created_at: string;
}

export interface TransformationLog { id: string; dataset_version_id: string; step: string; params: Record<string, unknown>; created_at: string; phase: number }

export interface DatasetDetail {
  dataset: SensorDataset; versions: DatasetVersion[]; quality: DataQualityReport | null;
  transformations: TransformationLog[]; preview_rows: Record<string, unknown>[];
}

export interface SourceReference {
  source_type: "sensor_series" | "maintenance_event" | "alarm_log" | "operator_log" | "document" | "inspection";
  source_id: string; locator: string | null; excerpt: string | null;
}

export interface EvidenceItem {
  evidence_id: string; case_id: string; kind: EvidenceKind; title: string; summary: string; source: SourceReference;
  observed_start: string | null; observed_end: string | null; recorded_at: string; hypothesis_ids: string[];
  polarity: Polarity; contribution: number; contribution_basis: "seeded_prior" | "computed"; content_hash: string;
  synthetic: boolean; provenance: Provenance;
}

export interface AnomalyInterval {
  id: string; case_id: string | null; asset_id: string; sensor_key: string; start: string; end: string;
  label: "normal" | "abnormal" | "shutdown"; severity: "low" | "medium" | "high"; description: string;
  method: "seeded_label" | "detector"; score: number | null; synthetic: boolean;
  run_id?: string | null; dataset_version_id?: string | null; detector?: DetectorName | null;
  phase?: "pre_trip" | "post_trip" | "no_trip_reference" | null; affected_sensors?: string[];
  contributions?: Record<string, number>; n_points?: number | null;
}

export type DetectorName = "robust_z" | "isolation_forest";

export interface LineageStep { step: string; detail: string; rows_in: number; rows_out: number; params: Record<string, unknown> }

export interface DetectionRequest {
  dataset_id: string; version?: number; detector: DetectorName; threshold?: number; baseline_fraction?: number;
  smoothing_window?: number; case_id?: string;
}

export interface DetectionRun {
  id: string; dataset_id: string; dataset_version_id: string; dataset_version: number; input_sha256: string;
  asset_id: string | null; case_id: string | null; detector: DetectorName; params: Record<string, unknown>;
  threshold: number; threshold_basis: string; status: "complete" | "failed"; n_rows: number; n_operating_rows: number;
  n_shutdown_rows: number; baseline_start: string; baseline_end: string; baseline_rows: number; trip_at: string | null;
  trip_source: "request" | "case" | "detected_shutdown" | "none"; sensors_analysed: string[];
  sensors_skipped: { sensor: string; reason: string }[];
  baselines: { sensor: string; median: number; mad: number; scale_used: number; scale_method: string }[];
  contributions: Record<string, number>; fault_interval_count: number; shutdown_interval_count: number;
  flagged_points: number; lineage: LineageStep[]; warnings: string[]; execution_metrics?: Record<string, number>;
  computed: boolean; input_origin?: string | null; created_at: string;
}

export interface DetectionRunDetail {
  run: DetectionRun; intervals: AnomalyInterval[];
  scores: { timestamps: string[]; score: (number | null)[]; state: ("baseline" | "operating" | "shutdown")[]; downsample_step: number };
}

export interface DatasetSeries {
  dataset_id: string; dataset_version_id: string; timestamps: string[];
  channels: { sensor_key: string; values: (number | null)[] }[]; lineage: LineageStep[]; downsample_step: number;
}

export interface TimelineEvent {
  at: string; kind: "anomaly" | "maintenance" | "alarm" | "trip" | "case" | "inspection" | "operator"; label: string; ref_id: string | null;
}

export interface Hypothesis {
  id: string; case_id: string; title: string; component: string; mechanism: string;
  status: "candidate" | "supported" | "refuted" | "open"; prior_score: number; score_basis: "seeded_prior" | "computed" | "user_supplied";
  supporting_evidence_ids: string[]; contradicting_evidence_ids: string[]; synthetic: boolean;
}

export interface InvestigationCase {
  id: string; title: string; asset_id: string; status: CaseStatus; severity: "low" | "medium" | "high" | "critical";
  opened_at: string; downtime_start: string | null; downtime_end: string | null; downtime_hours: number | null;
  summary: string; owner: string; dataset_id: string | null; tags: string[]; timeline: TimelineEvent[];
  synthetic: boolean; provenance: Provenance;
}

export interface CaseSummary {
  id: string; title: string; asset_id: string; asset_name: string; status: CaseStatus; severity: string; opened_at: string;
  downtime_hours: number | null; hypothesis_count: number; evidence_count: number; synthetic: boolean;
}

export interface CaseDetail {
  case: InvestigationCase; asset: Asset; hypotheses: Hypothesis[]; evidence: EvidenceItem[];
  anomalies: AnomalyInterval[]; maintenance: MaintenanceEvent[];
}

export interface InvestigationReport {
  id: string; case_id: string; title: string; status: "draft" | "final"; format: "pdf" | "html" | "json";
  file_path: string | null; sections: string[]; verification_status: "verified" | "unverified" | "failed";
  verification_details: Record<string, unknown>; created_at: string;
}

export interface DashboardSummary {
  total_assets: number; open_investigations: number; assets_needing_attention: number; total_evidence_items: number;
  downtime_hours_open: number; status_counts: Record<AssetStatus, number>; latest_anomalies: AnomalyInterval[];
  recent_investigations: CaseSummary[]; activity: (TimelineEvent & { case_id: string })[];
  attention_assets: { id: string; tag: string; name: string; status: AssetStatus; image_key: string; criticality: string }[];
  featured_case_id: string | null; data_origin: string; seed_version: string | null; generated_at: string;
}

export interface Health { status: string; database: string; version: string; time: string }

export type RefType = "evidence" | "maintenance_event" | "anomaly_interval" | "detection_run" | "dataset_version";

export interface Citation {
  ref_type: RefType; ref_id: string; polarity: "supports" | "contradicts" | "related";
  basis: "seeded_link" | "engineering_rule" | "retrieval" | "detector_flag" | "seeded_label" | "sensor_rule";
  reason: string; source_id: string | null; locator: string | null; source_type: string | null; observed_at: string | null;
  dataset_version_id: string | null; content_hash: string | null; kind: string | null; similarity: number | null;
  temporal_weight: number | null; strength: number | null;
}

export interface ScoreBreakdown {
  temporal: number; sensor: number; maintenance: number; rules: number; contradiction: number; base: number;
  penalty_factor: number; final: number; maintenance_ref: string | null;
}

export interface RankedHypothesis {
  hypothesis_id: string; rank: number; title: string; component: string; mechanism: string; failure_mode: string | null;
  kind: "seeded_hypothesis" | "signature_finding"; prior_score: number | null; score: number;
  confidence: "high" | "moderate" | "limited" | "insufficient"; breakdown: ScoreBreakdown;
  supporting_evidence_ids: string[]; contradicting_evidence_ids: string[]; citations: Citation[];
  rule_checks: { name: string; passed: boolean | null; detail: string }[]; why: string[];
}

export interface RcaAnalysis {
  id: string; case_id: string | null; run_id: string | null; asset_id: string | null;
  anomaly_source: "computed_detector" | "seeded_label"; dataset_id: string | null; dataset_version_id: string | null;
  input_origin: string; input_label: string; status: "ranked" | "limited" | "insufficient"; reference_time: string | null;
  reference_basis: string; hypotheses: RankedHypothesis[]; summary: string[]; warnings: string[];
  sensor_roles: Record<string, string>; weights: Record<string, number>; parameters: Record<string, unknown>;
  retrieval_method: string; retrieval_mode?: "none" | "tfidf" | "semantic" | "hybrid" | "tfidf_fallback" | "mixed";
  retrieval_metrics?: Record<string, unknown>;
  execution_metrics?: {
    anomaly_detection_ms?: number | null; retrieval_ms?: number; rca_processing_ms?: number;
    input_preparation_ms?: number; total_ms?: number; total_includes_persistence?: boolean;
  };
  input_fingerprint: string; computed: boolean; created_at: string;
}

export interface BenchmarkRequest { fault_type: FaultType; detectors?: DetectorName[]; seed?: number }
export type FaultType = "bearing_wear" | "lubricant_degradation" | "sensor_drift" | "filter_fouling";
export interface BenchmarkDetectorResult {
  detector: DetectorName; threshold: number; precision: number; recall: number; f1: number;
  detection_delay_minutes: number | null; detected_fault_points: number;
  fault_intervals: { start: string; end: string; affected_sensors: string[] }[]; trip_at: string;
}
export interface BenchmarkResponse {
  scenario_id: string; fault_type: FaultType; fault_label: string; seed: number; synthetic: boolean; row_count: number;
  injected_at: string; trip_at: string; results: BenchmarkDetectorResult[]; disclaimer: string; computed_at: string;
}

export interface RcaRequest { case_id?: string; run_id?: string; use_seeded_labels?: boolean }

export interface ResolvedRecord { ref_id: string; ref_type: RefType; content_hash: string | null; record: Record<string, unknown> }

export interface ReviewStatement {
  text: string; type: "verified" | "interpretation" | "uncertainty"; category: string | null;
  citations: string[]; hypothesis_refs: string[]; rejected_citations: string[];
}
export interface AgentReview {
  id: string; analysis_id: string; case_id: string | null; role: "investigator" | "skeptic"; target_hypothesis_id: string | null;
  headline: string; statements: ReviewStatement[]; generator: "llm" | "deterministic_fallback"; model: string | null;
  fallback_reason: string | null; affects_scores: boolean; analysis_fingerprint: string; created_at: string;
  validation: { statements_received: number; statements_kept: number; citations_checked: number; citations_valid: number; rejected_citations: string[]; dropped: string[]; downgraded?: string[] };
}

export interface CfRequest { analysis_id: string; disabled_refs: string[]; weights?: Record<string, number>; penalty_weight?: number }
export interface PoolItem { ref_id: string; ref_type: RefType; kind: string | null; label: string; observed_at: string | null; cited_by: string[] }
export interface RankRow {
  hypothesis_id: string; title: string; rank: number; score: number; confidence: string; breakdown: ScoreBreakdown;
  supporting_evidence_ids: string[]; contradicting_evidence_ids: string[];
}
export interface CfDelta {
  hypothesis_id: string; title: string; original_rank: number; modified_rank: number; original_score: number; modified_score: number;
  delta_score: number; rank_change: number; original_contradiction: number; modified_contradiction: number;
}
export interface CfResult {
  analysis_id: string; case_id: string | null; engine: string; original: RankRow[]; modified: RankRow[]; deltas: CfDelta[];
  weights: Record<string, number>; penalty_weight: number; disabled_refs: string[]; unknown_refs: string[];
  leader_changed: boolean; original_matches_stored: boolean; linked_refs: string[]; pool: PoolItem[];
}
export interface CfScenario {
  id: string; case_id: string | null; analysis_id: string; name: string; disabled_refs: string[];
  weights: Record<string, number>; penalty_weight: number; result: CfResult; created_at: string;
}

export interface PublicConfig {
  app_name: string; app_env: string; api_version: string; database_engine: string; database_name: string;
  storage_backend: string; max_upload_mb: number; seed_version: string | null; seed: number | null;
}

// ── Phase 5: Evidence Ledger ──
export type VerifyState = "VERIFIED" | "MISMATCH" | "UNVERIFIABLE";
export interface LedgerEntry {
  sequence: number; evidence_id: string; title: string; kind: string; source_type: string | null; source_id: string | null;
  timestamp: string | null; dataset_version_id: string | null; provenance_source: string | null; synthetic: boolean;
  stored_fingerprint: string | null; sealed_payload_hash: string; recomputed_payload_hash: string | null;
  previous_hash: string | null; record_hash: string; chain_linked: boolean; state: VerifyState; detail: string;
}
export interface LedgerResponse {
  case_id: string; sealed_at: string | null; entry_count: number; chain_state: VerifyState;
  verified: number; mismatched: number; unverifiable: number; entries: LedgerEntry[]; unsealed_evidence_ids: string[];
  note: string; limitations: string[];
}

// ── Phase 5: Incident Replay ──
export interface ReplayChannel { sensor_key: string; name: string; unit: string; values: (number | null)[] }
export interface ReplayInterval { id: string; sensor_key: string; start: string; end: string; label: string; severity: string; description: string }
export interface ReplayEvent { at: string; available_at: string | null; kind: string; category: string; label: string; ref_id: string | null }
export interface ReplayEvidence {
  evidence_id: string; title: string; kind: string; summary: string; polarity: string; available_at: string | null;
  observed_start: string | null; observed_end: string | null; source_type: string | null; source_id: string | null;
  content_hash: string | null; future_only: boolean;
}
export interface ReplayBundle {
  case_id: string; dataset_id: string | null; dataset_version_id: string | null;
  window_start: string | null; window_end: string | null; trip_at: string | null;
  sensors: { timestamps: string[]; downsample_step: number; channels: ReplayChannel[] };
  intervals: ReplayInterval[]; events: ReplayEvent[]; evidence: ReplayEvidence[];
  has_historical_snapshots: boolean; ranking_disclaimer: string;
}

// ── Phase 5: Rank Stability ──
export interface StabilityFrequency {
  hypothesis_id: string; title: string; base_rank: number; top1_count: number; top3_count: number;
  top1_frequency: number; top3_frequency: number;
}
export interface StabilityResult {
  analysis_id: string; case_id: string | null; trials: number; seed: number; settings: Record<string, unknown>;
  base_leader: string | null; base_order: string[]; leader_changed_fraction: number;
  fragile: boolean; fragility_threshold: number; frequencies: StabilityFrequency[]; label: string; note: string;
}
export interface StabilityRequest { analysis_id: string; trials?: number; seed?: number; weight_jitter?: number; drop_probability?: number }
