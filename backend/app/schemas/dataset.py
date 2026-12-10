import uuid
import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, ConfigDict
from backend.app.database.models.dataset import DatasetStatus
from backend.app.database.models.preprocessing import PreprocessingStatus

class DatasetBase(BaseModel):
    name: str = Field(..., max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    target_column: Optional[str] = Field(None, max_length=255)

class DatasetCreate(DatasetBase):
    pass

class DatasetMetadataResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    column_names: Optional[List[str]] = None
    column_types: Optional[Dict[str, str]] = None
    summary_statistics: Optional[Dict[str, Any]] = None
    class_distribution: Optional[Dict[str, int]] = None
    missing_values_count: Optional[Dict[str, int]] = None
    infinite_values_count: Optional[Dict[str, int]] = None
    duplicate_count: int = 0
    duplicate_percentage: float = 0.0
    attack_coverage: Optional[Dict[str, Any]] = None
    feature_schema: Optional[Dict[str, Any]] = None
    quality_score: Optional[float] = None
    model_config = ConfigDict(from_attributes=True)

class DatasetResponse(DatasetBase):
    id: uuid.UUID
    file_path: str
    file_size_mb: float
    format: str
    row_count: Optional[int] = None
    feature_count: Optional[int] = None
    status: DatasetStatus
    is_selected: bool = False
    source_type: str = 'manual_upload'
    provenance: Optional[Dict[str, Any]] = None
    metadata_rel: Optional[DatasetMetadataResponse] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)

class DatasetCatalogItemResponse(BaseModel):
    id: str
    name: str
    full_title: str
    institution: str
    year: int
    citation: str
    official_url: str
    paper_url: str
    topology_description: str
    capture_tool: str
    format: str
    feature_count: int
    target_column_default: str
    target_candidates: List[str]
    attack_categories: List[str]
    key_features: List[str]
    recommended_model: str
    download_size_full_mb: float
    download_size_sample_mb: float
    sample_records_count: int

class DatasetAcquisitionRequest(BaseModel):
    catalog_id: str = Field(..., description='unsw-nb15, cic-ids2017, cse-cic-ids2018, bot-iot, cic-ddos2019, ton-iot')
    sample_only: bool = Field(default=True, description='Acquire lightweight representative sample (2-4 MB) to preserve host storage')
    custom_name: Optional[str] = None

class DatasetInspectResponse(BaseModel):
    dataset_id: uuid.UUID
    name: str
    file_path: str
    file_size_mb: float
    format: str
    row_count: int
    feature_count: int
    memory_footprint_mb: float
    delimiter: str
    column_names: List[str]
    column_types: Dict[str, str]
    summary_statistics: Dict[str, Any]
    missing_values_count: Dict[str, int]
    missing_percentage: float
    infinite_values_count: Dict[str, int]
    total_infinite_values: int
    duplicate_count: int
    duplicate_percentage: float
    target_identification: Dict[str, Any]
    target_column: Optional[str]
    class_distribution: Dict[str, int]
    attack_coverage: Dict[str, Any]
    quality_score: float
    provenance: Optional[Dict[str, Any]] = None

class DatasetCompareRequest(BaseModel):
    dataset_ids: List[uuid.UUID] = Field(..., min_length=2, max_length=4)

class DatasetCompareResponse(BaseModel):
    dataset_count: int
    datasets: List[Dict[str, Any]]
    feature_analysis: Dict[str, Any]
    merge_safety: Dict[str, Any]
    attack_taxonomy_coverage_matrix: Dict[str, Any]

class DatasetRecommendRequest(BaseModel):
    topology: str = Field(default='enterprise', description='enterprise, cloud, iot, datacenter')
    threat_focus: str = Field(default='all_round', description='dos, botnet, reconnaissance, bruteforce, web, all_round')
    target_model: str = Field(default='neural_1dcnn', description='neural_1dcnn, deep_mlp, random_forest, xgboost')

class DatasetRecommendItem(BaseModel):
    dataset_id: str
    name: str
    full_title: str
    institution: str
    match_score: int
    threat_alignment_score: float
    topology_alignment_score: float
    feature_richness_score: float
    resource_feasibility_score: float
    primary_reason: str
    recommended_model: str
    recommended_preprocessing: str
    feature_count: int
    sample_size_mb: float
    attack_categories_count: int
    pros: List[str]
    cons: List[str]
    suitability: str

class PreprocessingRequest(BaseModel):
    scaler_type: str = Field(default='standard', description='standard, minmax, robust')
    encoding_type: str = Field(default='onehot', description='onehot, ordinal')
    imputation_strategy: str = Field(default='median', description='median, mean, zero')
    target_mode: str = Field(default='binary', description='binary, multiclass')
    feature_selection_strategy: str = Field(default='variance_threshold', description='variance_threshold, none')
    imbalance_strategy: str = Field(default='class_weight', description='class_weight, random_oversample, none')
    train_ratio: float = Field(default=0.7, gt=0, lt=1)
    val_ratio: float = Field(default=0.15, ge=0, lt=1)
    test_ratio: float = Field(default=0.15, ge=0, lt=1)
    split_strategy: str = Field(default='stratified', description='stratified, chronological, group_aware')

class PreprocessingResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    scaler_type: str
    encoding_type: str
    imputation_strategy: str
    target_mode: str = 'binary'
    feature_selection_strategy: str = 'variance_threshold'
    imbalance_strategy: str = 'class_weight'
    train_ratio: float
    val_ratio: float
    test_ratio: float
    output_tensor_path: Optional[str] = None
    output_parquet_dir: Optional[str] = None
    preprocessor_artifact_path: Optional[str] = None
    feature_names: Optional[List[str]] = None
    feature_count_out: Optional[int] = None
    train_records_count: Optional[int] = None
    val_records_count: Optional[int] = None
    test_records_count: Optional[int] = None
    class_distribution_out: Optional[Dict[str, int]] = None
    leakage_check_passed: bool = True
    metadata_summary: Optional[Dict[str, Any]] = None
    status: PreprocessingStatus
    error_message: Optional[str] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)
