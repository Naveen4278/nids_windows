import {
  SystemHealth,
  DetectionEvent,
  BackgroundJob,
  DatasetItem,
  DatasetCatalogItem,
  DatasetInspectionReport,
  DatasetComparisonResult,
  DatasetRecommendation,
  PreprocessingRun,
} from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080";

export async function fetchSystemHealth(): Promise<SystemHealth> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/health`, { cache: "no-store" });
    if (!res.ok) {
      throw new Error(`Failed to fetch health: ${res.status}`);
    }
    return await res.json();
  } catch (error) {
    console.error("Health check error:", error);
    return {
      status: "degraded",
      app_name: "Enhanced NIDS",
      version: "1.0.0",
      environment: "development",
      timestamp: new Date().toISOString(),
      database_connected: false,
      hardware: {
        platform: "Host Platform",
        machine: "x86_64",
        processor: "Host Processor",
        cpu_percent: 0,
        cpu_count_logical: 8,
      },
      ram: {
        total_gb: 16.0,
        available_gb: 8.0,
        used_gb: 8.0,
        percent: 50.0,
        is_near_capacity: false,
      },
      disk: {
        total_gb: 256.0,
        free_gb: 50.0,
        used_gb: 206.0,
        percent: 80.0,
        has_sufficient_space: true,
      },
      deep_learning: {
        framework: "PyTorch",
        framework_version: "2.x",
        mps_available: false,
        mps_built: false,
        cuda_available: false,
        active_device: "cpu",
        device_name: "Host Accelerator",
      },
      storage: {
        root_path: "./data",
        total_used_mb: 1.2,
        total_used_gb: 0.001,
        quota_max_gb: 20.0,
        quota_usage_percent: 0.01,
        directory_usage_mb: {
          raw: 0,
          processed: 0,
          models: 0,
          checkpoints: 0,
          reports: 0,
          logs: 0,
        },
      },
    };
  }
}

export async function fetchRecentEvents(): Promise<DetectionEvent[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/detection/events?limit=10`, { cache: "no-store" });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function fetchJobs(): Promise<BackgroundJob[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/training/jobs`, { cache: "no-store" });
    if (!res.ok) return [];
    const data = await res.json();
    return data.jobs || [];
  } catch {
    return [];
  }
}

export async function fetchDashboardStats(): Promise<any | null> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/dashboard/stats`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function fetchActiveModel(): Promise<any | null> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/models/active`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function fetchDatasets(
  page = 1,
  pageSize = 50,
  format = "ALL"
): Promise<{ total: number; items: DatasetItem[] }> {
  const url = new URL(`${API_BASE}/api/v1/datasets`);
  url.searchParams.set("page", page.toString());
  url.searchParams.set("page_size", pageSize.toString());
  if (format && format !== "ALL") {
    url.searchParams.set("format", format.toLowerCase());
  }
  const res = await fetch(url.toString(), { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to load datasets (${res.status})`);
  }
  const data = await res.json();
  return { total: data.total || 0, items: data.items || [] };
}

export async function fetchDatasetCatalog(): Promise<DatasetCatalogItem[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/datasets/catalog`, { cache: "no-store" });
    if (!res.ok) return [];
    return await res.json();
  } catch (err) {
    console.error("fetchDatasetCatalog error:", err);
    return [];
  }
}

export async function acquireDataset(
  catalogId: string,
  sampleOnly: boolean = true,
  customName?: string
): Promise<DatasetItem> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/acquire`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      catalog_id: catalogId,
      sample_only: sampleOnly,
      custom_name: customName,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Acquisition failed" }));
    throw new Error(err.detail || err.error?.message || "Failed to acquire dataset");
  }
  return await res.json();
}

export async function uploadDataset(formData: FormData): Promise<DatasetItem> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/upload`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Upload failed" }));
    throw new Error(err.detail || err.error?.message || "Failed to upload dataset");
  }
  return await res.json();
}

export async function inspectDataset(datasetId: string): Promise<DatasetInspectionReport> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/${datasetId}/inspect`, { cache: "no-store" });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Inspection failed" }));
    throw new Error(err.detail || "Failed to inspect dataset");
  }
  return await res.json();
}

export async function compareDatasets(datasetIds: string[]): Promise<DatasetComparisonResult> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dataset_ids: datasetIds }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Comparison failed" }));
    throw new Error(err.detail || "Failed to compare datasets");
  }
  return await res.json();
}

export async function recommendDatasets(
  topology = "enterprise",
  threatFocus = "all_round",
  targetModel = "neural_1dcnn"
): Promise<DatasetRecommendation[]> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/recommend`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      topology,
      threat_focus: threatFocus,
      target_model: targetModel,
    }),
  });
  if (!res.ok) return [];
  return await res.json();
}

export async function selectDataset(datasetId: string): Promise<DatasetItem> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/${datasetId}/select`, {
    method: "POST",
  });
  if (!res.ok) {
    throw new Error("Failed to select dataset");
  }
  return await res.json();
}

export async function fetchSelectedDataset(): Promise<DatasetItem | null> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/datasets/selected`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function deleteDataset(datasetId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/${datasetId}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new Error("Failed to delete dataset");
  }
}

export async function triggerPreprocessing(
  datasetId: string,
  payload: {
    scaler_type: string;
    encoding_type: string;
    imputation_strategy: string;
    target_mode: string;
    feature_selection_strategy: string;
    imbalance_strategy: string;
    train_ratio: number;
    val_ratio: number;
    test_ratio: number;
  }
): Promise<PreprocessingRun> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/${datasetId}/preprocess`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Preprocessing failed" }));
    throw new Error(err.detail || "Failed to trigger preprocessing");
  }
  return await res.json();
}

export async function fetchPreprocessingRuns(): Promise<PreprocessingRun[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/datasets/preprocessing/runs`, { cache: "no-store" });
    if (!res.ok) return [];
    return await res.json();
  } catch (err) {
    console.error("fetchPreprocessingRuns error:", err);
    return [];
  }
}

export async function fetchPreprocessingRun(runId: string): Promise<PreprocessingRun> {
  const res = await fetch(`${API_BASE}/api/v1/datasets/preprocessing/runs/${runId}`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error("Preprocessing run not found");
  }
  return await res.json();
}

export async function fetchMLAlgorithms(): Promise<Record<string, any>> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/training/ml/algorithms`, { cache: "no-store" });
    if (!res.ok) return {};
    return await res.json();
  } catch (err) {
    console.error("fetchMLAlgorithms error:", err);
    return {};
  }
}

export async function trainMLModel(payload: any, wait: boolean = true): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/training/ml/train?wait=${wait}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Training execution failed" }));
    throw new Error(err.detail || "Training failed");
  }
  return await res.json();
}

export async function fetchDLArchitectures(): Promise<Record<string, any>> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/training/dl/architectures`, { cache: "no-store" });
    if (!res.ok) return {};
    return await res.json();
  } catch (err) {
    console.error("fetchDLArchitectures error:", err);
    return {};
  }
}

export async function trainDLModel(payload: any, wait: boolean = true): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/training/dl/train?wait=${wait}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Deep learning training failed" }));
    throw new Error(err.detail || "DL Training failed");
  }
  return await res.json();
}

export async function fetchModels(): Promise<any[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/models`, { cache: "no-store" });
    if (!res.ok) return [];
    return await res.json();
  } catch (err) {
    console.error("fetchModels error:", err);
    return [];
  }
}

export async function activateModelVersion(modelId: string, versionId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/models/${modelId}/versions/${versionId}/activate`, {
    method: "POST",
  });
  if (!res.ok) {
    throw new Error("Failed to activate model version");
  }
  return await res.json();
}

export async function predictWithModel(flowData: Record<string, any>, modelVersionId?: string): Promise<any> {
  const url = modelVersionId
    ? `${API_BASE}/api/v1/models/predict?model_version_id=${modelVersionId}`
    : `${API_BASE}/api/v1/models/predict`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(flowData),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Inference failed" }));
    throw new Error(err.detail || "Prediction request failed");
  }
  return await res.json();
}


export interface SelectionPolicyDefinition {
  description: string;
  weights: Record<string, number>;
}

export interface ModelRankingCandidate {
  version_id: string;
  model_id: string;
  model_name: string;
  architecture: string;
  framework: string;
  version_string: string;
  status: string;
  is_eligible: boolean;
  rejection_reason: string | null;
  macro_f1: number;
  minority_recall: number;
  weighted_f1: number;
  validation_performance: number;
  generalization_stability: number;
  latency_ms: number;
  file_size_mb: number;
  test_accuracy: number;
  test_precision: number;
  test_recall: number;
  test_f1: number;
  auc_roc: number | null;
  artifact_path: string;
  sha256_checksum: string;
  score: number;
  is_compatible: boolean;
  compatibility_warning: string | null;
  is_current_active: boolean;
  explanation: {
    composite_score: number;
    rank: number;
    pros: string[];
    cautions: string[];
    summary: string;
  };
}

export interface ModelComparisonResponse {
  policy: string;
  policy_weights: Record<string, number>;
  total_models_evaluated: number;
  eligible_models_count: number;
  top_selected_model: ModelRankingCandidate | null;
  rankings: ModelRankingCandidate[];
}

export interface SelectionHistoryItem {
  id: string;
  policy: string;
  action_type: string;
  environment: string;
  selection_score: number;
  explanation: Record<string, any>;
  created_at: string;
  selected_model: {
    version_id: string;
    version_string: string;
    model_name: string;
    architecture: string;
  };
  previous_model?: {
    version_id: string;
    version_string?: string;
    model_name?: string;
  } | null;
}

export async function fetchSelectionPolicies(): Promise<Record<string, SelectionPolicyDefinition>> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/models/selection/policies`, { cache: "no-store" });
    if (!res.ok) return {};
    return await res.json();
  } catch (err) {
    console.error("fetchSelectionPolicies error:", err);
    return {};
  }
}

export async function compareModels(payload: {
  policy: string;
  custom_weights?: Record<string, number>;
  preprocessor_run_id?: string;
}): Promise<ModelComparisonResponse> {
  const res = await fetch(`${API_BASE}/api/v1/models/compare/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Comparison evaluation failed" }));
    throw new Error(err.detail || "Model comparison failed");
  }
  return await res.json();
}

export async function activateSelectedModel(payload: {
  model_version_id: string;
  environment?: string;
  policy?: string;
  reason?: string;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/models/selection/activate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Activation failed" }));
    throw new Error(err.detail || "Model activation failed");
  }
  return await res.json();
}

export async function rollbackModel(payload?: {
  environment?: string;
  target_version_id?: string;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/models/selection/rollback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Rollback failed" }));
    throw new Error(err.detail || "Model rollback failed");
  }
  return await res.json();
}

export async function fetchSelectionHistory(limit: number = 30): Promise<SelectionHistoryItem[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/models/selection/history?limit=${limit}`, { cache: "no-store" });
    if (!res.ok) return [];
    return await res.json();
  } catch (err) {
    console.error("fetchSelectionHistory error:", err);
    return [];
  }
}


export interface FlowPredictionResult {
  prediction_id: string;
  detection_event_id: string | null;
  alert_id: string | null;
  timestamp: string;
  source_ip: string;
  destination_ip: string;
  source_port: number;
  destination_port: number;
  protocol: string;
  packet_length: number;
  flow_duration: number;
  is_attack: boolean;
  prediction_label: string;
  attack_category: string | null;
  confidence: number;
  confidence_scores?: number[] | null;
  inference_latency_ms: number;
  model_name: string;
  model_architecture: string;
  model_version_id: string;
  version_string: string;
}

export interface BatchCsvResult {
  batch_id: string;
  total_samples: number;
  normal_samples: number;
  attack_samples: number;
  attack_rate_percent: number;
  attack_category_breakdown: Record<string, number>;
  alerts_generated: number;
  average_inference_latency_ms: number;
  model_version_id: string;
  model_name: string;
  version_string: string;
}

export interface StreamStatusResult {
  queue_depth: number;
  queue_capacity: number;
  total_enqueued: number;
  total_processed: number;
  total_attacks_detected: number;
  total_alerts_generated: number;
  throughput_flows_per_sec: number;
  average_latency_ms: number;
  active_subscribers_count: number;
  simulator: {
    is_running: boolean;
    rate_per_second: number;
    attack_ratio: number;
    mode: string;
    total_generated: number;
    attacks_generated: number;
    label: string;
    safety_notice: string;
  };
}

export async function predictFlow(payload: Record<string, any>): Promise<FlowPredictionResult> {
  const res = await fetch(`${API_BASE}/api/v1/detection/predict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Inference failed" }));
    throw new Error(err.detail || "Prediction request failed");
  }
  return await res.json();
}

export async function predictBatchCsv(file: File, modelVersionId?: string): Promise<BatchCsvResult> {
  const formData = new FormData();
  formData.append("file", file);

  const url = modelVersionId
    ? `${API_BASE}/api/v1/detection/batch/csv?model_version_id=${modelVersionId}`
    : `${API_BASE}/api/v1/detection/batch/csv`;

  const res = await fetch(url, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Batch CSV processing failed" }));
    throw new Error(err.detail || "Batch classification failed");
  }
  return await res.json();
}

export async function fetchPredictionHistory(
  page: number = 1,
  pageSize: number = 25,
  isAttack?: boolean,
  search?: string
): Promise<{ page: number; page_size: number; total: number; items: any[] }> {
  try {
    const url = new URL(`${API_BASE}/api/v1/detection/history`);
    url.searchParams.set("page", page.toString());
    url.searchParams.set("page_size", pageSize.toString());
    if (isAttack !== undefined) {
      url.searchParams.set("is_attack", isAttack.toString());
    }
    if (search) {
      url.searchParams.set("search", search);
    }
    const res = await fetch(url.toString(), { cache: "no-store" });
    if (!res.ok) return { page: 1, page_size: pageSize, total: 0, items: [] };
    return await res.json();
  } catch (err) {
    console.error("fetchPredictionHistory error:", err);
    return { page: 1, page_size: pageSize, total: 0, items: [] };
  }
}

export async function fetchDetectionEvents(limit: number = 50, isAttack?: boolean): Promise<any[]> {
  try {
    const url = new URL(`${API_BASE}/api/v1/detection/events`);
    url.searchParams.set("limit", limit.toString());
    if (isAttack !== undefined) {
      url.searchParams.set("is_attack", isAttack.toString());
    }
    const res = await fetch(url.toString(), { cache: "no-store" });
    if (!res.ok) return [];
    return await res.json();
  } catch (err) {
    console.error("fetchDetectionEvents error:", err);
    return [];
  }
}

export async function fetchStreamStatus(): Promise<StreamStatusResult | null> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/detection/stream/status`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.error("fetchStreamStatus error:", err);
    return null;
  }
}

export async function pushStreamFlows(flows: any[]): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/detection/stream/push`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ flows }),
  });
  if (!res.ok) throw new Error("Failed to enqueue flows into stream");
  return await res.json();
}

export async function startTrafficSimulator(
  ratePerSecond: number = 5,
  attackRatio: number = 0.25,
  mode: string = "mixed"
): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/detection/simulator/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      rate_per_second: ratePerSecond,
      attack_ratio: attackRatio,
      mode: mode,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to start simulator" }));
    throw new Error(err.detail || "Could not start simulator");
  }
  return await res.json();
}

export async function stopTrafficSimulator(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/detection/simulator/stop`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to stop simulator");
  return await res.json();
}

export function getExportUrl(format: "csv" | "json", isAttack?: boolean, limit: number = 5000): string {
  const url = new URL(`${API_BASE}/api/v1/detection/export`);
  url.searchParams.set("format", format);
  url.searchParams.set("limit", limit.toString());
  if (isAttack !== undefined) {
    url.searchParams.set("is_attack", isAttack.toString());
  }
  return url.toString();
}



export interface FeatureImportanceItem {
  rank: number;
  feature_name: string;
  importance_score: number;
  mean_abs_shap: number;
}

export interface GlobalImportanceResponse {
  model_version_id: string;
  model_name: string;
  architecture: string;
  version_string: string;
  framework?: string;
  total_features_analyzed: number;
  baseline_value: number;
  global_feature_importance: FeatureImportanceItem[];
}

export interface FeatureContributionItem {
  feature_name: string;
  feature_value: number;
  contribution: number;
  direction: "attack" | "normal";
  absolute_impact: number;
}

export interface LocalExplanationResponse {
  model_version_id: string;
  model_name: string;
  architecture: string;
  prediction_id?: string;
  base_value: number;
  output_value: number;
  predicted_probability: number;
  top_features_pushing_attack: FeatureContributionItem[];
  top_features_pushing_normal: FeatureContributionItem[];
  all_contributions: FeatureContributionItem[];
}

export interface ExplanationHistoryItem {
  id: string;
  model_version_id: string;
  model_name: string;
  version_string: string;
  explanation_type: string;
  baseline_value: number;
  output_value: number;
  feature_count: number;
  summary_notes?: string;
  created_at?: string;
}

export async function fetchGlobalImportance(
  modelVersionId?: string,
  maxBackgroundSamples: number = 50
): Promise<GlobalImportanceResponse> {
  const res = await fetch(`${API_BASE}/api/v1/explainability/global`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      model_version_id: modelVersionId,
      max_background_samples: maxBackgroundSamples,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to compute global SHAP importance" }));
    throw new Error(err.detail || "Global importance calculation failed");
  }
  return await res.json();
}

export async function fetchLocalExplanation(
  flowInput: Record<string, any>,
  modelVersionId?: string,
  predictionId?: string
): Promise<LocalExplanationResponse> {
  const res = await fetch(`${API_BASE}/api/v1/explainability/local`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      flow_input: flowInput,
      model_version_id: modelVersionId,
      prediction_id: predictionId,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to compute local SHAP explanation" }));
    throw new Error(err.detail || "Local explanation calculation failed");
  }
  return await res.json();
}

export async function fetchPredictionExplanation(predictionId: string): Promise<LocalExplanationResponse> {
  const res = await fetch(`${API_BASE}/api/v1/explainability/prediction/${predictionId}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Prediction explanation not found" }));
    throw new Error(err.detail || "Failed to explain prediction");
  }
  return await res.json();
}

export async function fetchExplanationHistory(limit: number = 20): Promise<ExplanationHistoryItem[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/explainability/history?limit=${limit}`, {
      cache: "no-store",
    });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}


export interface ReportItem {
  id: string;
  title: string;
  category: "incident_summary" | "model_audit" | "compliance";
  format: "pdf" | "csv" | "json";
  file_path: string;
  file_size_kb: number;
  generated_by?: string;
  parameters?: Record<string, any>;
  status: string;
  created_at: string;
  updated_at: string;
}

export async function fetchReports(): Promise<ReportItem[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/reports`, { cache: "no-store" });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function generateReport(payload: {
  title: string;
  category: "incident_summary" | "model_audit" | "compliance";
  format: "pdf" | "csv" | "json";
  parameters?: Record<string, any>;
}): Promise<ReportItem> {
  const res = await fetch(`${API_BASE}/api/v1/reports/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to generate report" }));
    throw new Error(err.detail || "Report generation failed");
  }
  return await res.json();
}

export function getReportDownloadUrl(reportId: string): string {
  return `${API_BASE}/api/v1/reports/${reportId}/download`;
}


export interface AttackDistributionItem {
  category: string;
  count: number;
  percentage: number;
}

export interface ProtocolBreakdownItem {
  protocol: string;
  count: number;
}

export interface TopAttackerEntityItem {
  ip: string;
  attacks: number;
  primary_type: string;
  location: string;
}

export interface HourlyTrendPointItem {
  hour: string;
  count: number;
}

export interface DetectionSummaryResponse {
  total_events: number;
  benign_count: number;
  attack_count: number;
  threat_ratio: number;
  avg_latency_ms: number;
  attack_breakdown: AttackDistributionItem[];
  protocol_breakdown: ProtocolBreakdownItem[];
  top_attackers: TopAttackerEntityItem[];
  hourly_trend: HourlyTrendPointItem[];
  recent_activity: any[];
}

export async function fetchAnalyticsSummary(): Promise<DetectionSummaryResponse> {
  const res = await fetch(`${API_BASE}/api/v1/analytics/summary`, { cache: "no-store" });
  if (!res.ok) throw new Error("Failed to load analytics telemetry");
  return await res.json();
}


export interface SystemSettings {
  ram_limit_percent: number;
  storage_quota_gb: number;
  min_free_disk_gb: number;
  accelerator_device: string;
  mps_cache_clearance: string;
  confidence_threshold: number;
  retention_days: number;
  database_url: string;
  database_connected: boolean;
  environment: string;
  version: string;
}

export async function fetchSystemSettings(): Promise<SystemSettings> {
  const res = await fetch(`${API_BASE}/api/v1/system/settings`, { cache: "no-store" });
  if (!res.ok) throw new Error("Failed to load system settings");
  return await res.json();
}

export async function updateSystemSettings(payload: Partial<SystemSettings>): Promise<SystemSettings> {
  const res = await fetch(`${API_BASE}/api/v1/system/settings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to update system settings" }));
    throw new Error(err.detail || "System settings update failed");
  }
  return await res.json();
}

export async function fetchSystemLogs(limit: number = 20): Promise<any[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/system/logs?limit=${limit}`, { cache: "no-store" });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}


export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export async function loginUser(credentials: { email: string; password: string }): Promise<AuthToken> {
  const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(credentials),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Authentication failed" }));
    throw new Error(err.detail || "Invalid email or password");
  }
  const data: AuthToken = await res.json();
  if (typeof window !== "undefined" && data.access_token) {
    localStorage.setItem("nids_access_token", data.access_token);
    localStorage.setItem("nids_user", JSON.stringify(data.user));
  }
  return data;
}

export async function getCurrentUser(): Promise<UserProfile | null> {
  if (typeof window === "undefined") return null;
  const token = localStorage.getItem("nids_access_token");
  if (!token) return null;
  try {
    const res = await fetch(`${API_BASE}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export function logoutUser(): void {
  if (typeof window !== "undefined") {
    localStorage.removeItem("nids_access_token");
    localStorage.removeItem("nids_user");
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("nids_access_token");
}


export interface BigDataStatus {
  big_data_mode: string;
  distributed_mode: boolean;
  execution_note: string;
  streaming_backend: string;
  streaming_processor: string;
  local_queue: {
    depth: number;
    total_enqueued: number;
    total_processed: number;
    throughput_fps: number;
    active_subscribers: number;
  };
  kafka: {
    broker: string;
    is_connected: boolean;
    mode: string;
    total_published: number;
    total_failed: number;
    total_dlq: number;
    buffer_depth: number;
    dlq_depth: number;
  };
  spark: {
    app_name: string;
    master: string;
    execution_mode: string;
    micro_batch_window_sec: number;
    watermark_delay_min: number;
    total_transformed: number;
    total_inferred: number;
    total_attacks_detected: number;
  };
  hdfs: {
    root_path: string;
    storage_type: string;
    total_size_mb: number;
    total_size_gb: number;
    max_quota_gb: number;
    quota_usage_percent: number;
    tiers: {
      raw: { path: string; file_count: number; size_mb: number; format: string };
      processed: { path: string; file_count: number; size_mb: number; format: string };
      archive: { path: string; file_count: number; size_mb: number; format: string };
    };
  };
}

export async function fetchBigDataStatus(): Promise<BigDataStatus | null> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/bigdata/status`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function publishKafkaFlow(flow: Record<string, any>, topic?: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/bigdata/kafka/publish`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ flow, topic }),
  });
  if (!res.ok) throw new Error("Failed to publish to Kafka");
  return await res.json();
}

export async function fetchKafkaMessages(topic: string = "nids.events.raw", limit: number = 20): Promise<any[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/bigdata/kafka/messages?topic=${topic}&limit=${limit}`, { cache: "no-store" });
    if (!res.ok) return [];
    const data = await res.json();
    return data.messages || [];
  } catch {
    return [];
  }
}

export async function fetchKafkaDlq(limit: number = 20): Promise<any[]> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/bigdata/kafka/dlq?limit=${limit}`, { cache: "no-store" });
    if (!res.ok) return [];
    const data = await res.json();
    return data.dlq_messages || [];
  } catch {
    return [];
  }
}

export async function fetchHdfsStats(): Promise<any> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/bigdata/hdfs/stats`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function triggerHdfsArchive(retentionDays: number = 30): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/bigdata/hdfs/archive`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ retention_days: retentionDays }),
  });
  if (!res.ok) throw new Error("Failed to trigger HDFS archival");
  return await res.json();
}
