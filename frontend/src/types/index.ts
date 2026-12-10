export interface RAMHealth {
  total_gb: number;
  available_gb: number;
  used_gb: number;
  percent: number;
  is_near_capacity: boolean;
}

export interface DiskHealth {
  total_gb: number;
  free_gb: number;
  used_gb: number;
  percent: number;
  has_sufficient_space: boolean;
}

export interface DeepLearningHealth {
  framework: string;
  framework_version: string;
  mps_available: boolean;
  mps_built: boolean;
  cuda_available?: boolean;
  active_device: string;
  device_name: string;
}

export interface StorageHealth {
  root_path: string;
  total_used_mb: number;
  total_used_gb: number;
  quota_max_gb: number;
  quota_usage_percent: number;
  directory_usage_mb: Record<string, number>;
}

export interface SystemHealth {
  status: "healthy" | "degraded";
  app_name: string;
  version: string;
  environment: string;
  timestamp: string;
  database_connected: boolean;
  hardware: {
    platform: string;
    machine: string;
    processor: string;
    cpu_percent: number;
    cpu_count_logical: number;
  };
  ram: RAMHealth;
  disk: DiskHealth;
  deep_learning: DeepLearningHealth;
  storage: StorageHealth;
}

export interface DetectionEvent {
  id: string;
  timestamp: string;
  source_ip: string;
  destination_ip: string;
  protocol: string;
  is_attack: boolean;
  prediction_label: string;
  attack_category?: string;
  confidence: number;
  inference_latency_ms: number;
  model_version?: string;
}

export interface BackgroundJob {
  id: string;
  name: string;
  job_type: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  progress: number;
  current_stage: string;
  created_at: string;
  duration_seconds?: number;
}

export interface DatasetMetadata {
  id: string;
  dataset_id: string;
  column_names?: string[];
  column_types?: Record<string, string>;
  summary_statistics?: Record<string, any>;
  class_distribution?: Record<string, number>;
  missing_values_count?: Record<string, number>;
  infinite_values_count?: Record<string, number>;
  duplicate_count: number;
  duplicate_percentage: number;
  attack_coverage?: {
    canonical_taxonomy_total: number;
    covered_count: number;
    coverage_ratio: number;
    covered_categories: string[];
    missing_categories: string[];
    class_to_taxonomy_map: Record<string, string>;
  };
  feature_schema?: Record<string, any>;
  quality_score?: number;
}

export interface DatasetItem {
  id: string;
  name: string;
  description?: string;
  file_path: string;
  file_size_mb: number;
  format: string;
  row_count?: number;
  feature_count?: number;
  status: "pending" | "processing" | "ready" | "failed";
  is_selected: boolean;
  target_column?: string;
  source_type: string;
  provenance?: Record<string, any>;
  metadata_rel?: DatasetMetadata;
  created_at: string;
  updated_at: string;
}

export interface DatasetCatalogItem {
  id: string;
  name: string;
  full_title: string;
  institution: string;
  year: number;
  citation: string;
  official_url: string;
  paper_url: string;
  topology_description: string;
  capture_tool: string;
  format: string;
  feature_count: number;
  target_column_default: string;
  target_candidates: string[];
  attack_categories: string[];
  key_features: string[];
  recommended_model: string;
  download_size_full_mb: number;
  download_size_sample_mb: number;
  sample_records_count: number;
}

export interface DatasetInspectionReport {
  dataset_id: string;
  name: string;
  file_path: string;
  file_size_mb: number;
  format: string;
  row_count: number;
  feature_count: number;
  memory_footprint_mb: number;
  delimiter: string;
  column_names: string[];
  column_types: Record<string, string>;
  summary_statistics: Record<string, any>;
  missing_values_count: Record<string, number>;
  missing_percentage: number;
  infinite_values_count: Record<string, number>;
  total_infinite_values: number;
  duplicate_count: number;
  duplicate_percentage: number;
  target_identification: {
    selected_target?: string;
    confidence_score: number;
    reason: string;
    candidates: string[];
  };
  target_column?: string;
  class_distribution: Record<string, number>;
  attack_coverage: {
    canonical_taxonomy_total: number;
    covered_count: number;
    coverage_ratio: number;
    covered_categories: string[];
    missing_categories: string[];
    class_to_taxonomy_map: Record<string, string>;
  };
  quality_score: number;
  provenance?: Record<string, any>;
}

export interface DatasetComparisonResult {
  dataset_count: number;
  datasets: Array<{
    id: string;
    name: string;
    format: string;
    file_size_mb: number;
    row_count: number;
    feature_count: number;
    target_column?: string;
    quality_score: number;
    missing_percentage: number;
    duplicate_percentage: number;
    covered_attack_categories: number;
    exclusive_features_count: number;
  }>;
  feature_analysis: {
    total_unique_features_across_all: number;
    shared_features_count: number;
    shared_features_sample: string[];
    pairwise_compatibility: Record<string, {
      dataset_a: string;
      dataset_b: string;
      shared_columns_count: number;
      jaccard_similarity_pct: number;
      is_compatible: boolean;
    }>;
  };
  merge_safety: {
    merge_compatible: boolean;
    minimum_jaccard_overlap_pct: number;
    warning_message: string;
  };
  attack_taxonomy_coverage_matrix: Record<string, Record<string, boolean>>;
}

export interface DatasetRecommendation {
  dataset_id: string;
  name: string;
  full_title: string;
  institution: string;
  match_score: number;
  threat_alignment_score: number;
  topology_alignment_score: number;
  feature_richness_score: number;
  resource_feasibility_score: number;
  primary_reason: string;
  recommended_model: string;
  recommended_preprocessing: string;
  feature_count: number;
  sample_size_mb: number;
  attack_categories_count: number;
  pros: string[];
  cons: string[];
  suitability: string;
}

export interface PreprocessingRun {
  id: string;
  dataset_id: string;
  scaler_type: string;
  encoding_type: string;
  imputation_strategy: string;
  target_mode: string;
  feature_selection_strategy: string;
  imbalance_strategy: string;
  train_ratio: number;
  val_ratio: number;
  test_ratio: number;
  output_tensor_path?: string;
  output_parquet_dir?: string;
  preprocessor_artifact_path?: string;
  feature_names?: string[];
  feature_count_out?: number;
  train_records_count?: number;
  val_records_count?: number;
  test_records_count?: number;
  class_distribution_out?: Record<string, number>;
  leakage_check_passed: boolean;
  metadata_summary?: Record<string, any>;
  status: "queued" | "processing" | "completed" | "failed";
  error_message?: string;
  created_at: string;
  updated_at: string;
}

export interface MLAlgorithmSpec {
  name: string;
  description: string;
  default_params: Record<string, any>;
  param_grid: Record<string, any>;
}

export interface MLTrainingPayload {
  name: string;
  preprocessing_run_id: string;
  algorithm: string;
  tune_hyperparameters: boolean;
  hyperparameters?: Record<string, any>;
  version_string?: string;
  description?: string;
}

export interface MLTrainingResult {
  model_name: string;
  algorithm: string;
  architecture: string;
  framework: string;
  version_string: string;
  artifact_path: string;
  sha256_checksum: string;
  file_size_mb: number;
  hyperparameters: Record<string, any>;
  best_cv_score?: number | null;
  training_time_seconds: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1_score: number;
  macro_f1: number;
  weighted_f1: number;
  auc_roc?: number | null;
  latency_ms: number;
  confusion_matrix: number[][];
  per_class_metrics: Record<string, any>;
  verified: boolean;
  features_count: number;
  train_records_count: number;
  test_records_count: number;
  model_id?: string;
  model_version_id?: string;
}

export interface EpochLog {
  epoch: number;
  train_loss: number;
  train_accuracy: number;
  val_loss: number;
  val_accuracy: number;
  val_f1: number;
  learning_rate: number;
  duration_seconds: number;
}

export interface DLTrainingPayload {
  name: string;
  preprocessing_run_id: string;
  architecture: "cnn_lstm" | "cnn_transformer";
  epochs: number;
  batch_size: number;
  learning_rate: number;
  seq_len: number;
  patience?: number;
  dropout?: number;
  weight_decay?: number;
  device_preference: "mps" | "cuda" | "cpu";
  version_string?: string;
  description?: string;
}

export interface DLTrainingResult {
  model_name: string;
  architecture: string;
  architecture_key: string;
  framework: string;
  device_used: string;
  fallback_to_cpu: boolean;
  version_string: string;
  epochs_completed: number;
  early_stopped: boolean;
  best_val_loss: number;
  best_val_accuracy: number;
  training_time_seconds: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1_score: number;
  macro_f1: number;
  weighted_f1: number;
  auc_roc?: number | null;
  latency_ms: number;
  confusion_matrix: number[][];
  per_class_metrics: Record<string, any>;
  epoch_logs: EpochLog[];
  checkpoint_path: string;
  artifact_path: string;
  sha256_checksum: string;
  file_size_mb: number;
  verified: boolean;
  train_records_count: number;
  test_records_count: number;
  model_id?: string;
  model_version_id?: string;
}
