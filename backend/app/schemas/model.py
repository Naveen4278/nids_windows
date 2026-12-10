import uuid
import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, ConfigDict
from backend.app.database.models.model import ModelCategory, ModelStatus

class ModelMetricResponse(BaseModel):
    id: uuid.UUID
    model_version_id: uuid.UUID
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    auc_roc: Optional[float] = None
    latency_ms: float
    confusion_matrix: Optional[Any] = None
    per_class_metrics: Optional[Dict[str, Any]] = None
    model_config = ConfigDict(from_attributes=True)

class ModelVersionCreate(BaseModel):
    version_string: str = Field(..., examples=['v1.0.0'])
    artifact_path: str
    file_size_mb: float = 0.0
    hyperparameters: Optional[Dict[str, Any]] = None
    metrics: Optional[Dict[str, float]] = None

class ModelVersionResponse(BaseModel):
    id: uuid.UUID
    model_id: uuid.UUID
    version_string: str
    artifact_path: str
    sha256_checksum: Optional[str] = None
    file_size_mb: float
    hyperparameters: Optional[Dict[str, Any]] = None
    status: ModelStatus
    metrics: Optional[ModelMetricResponse] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)

class ModelCreate(BaseModel):
    name: str = Field(..., max_length=255)
    category: ModelCategory = ModelCategory.DEEP_LEARNING
    architecture: str = Field(..., max_length=100)
    framework: str = Field(default='pytorch')
    description: Optional[str] = None

class ModelResponse(BaseModel):
    id: uuid.UUID
    name: str
    category: ModelCategory
    architecture: str
    framework: str
    description: Optional[str] = None
    versions: List[ModelVersionResponse] = []
    created_at: datetime.datetime
    updated_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)

class ActiveModelResponse(BaseModel):
    id: uuid.UUID
    model_version_id: uuid.UUID
    environment: str
    activated_at: datetime.datetime
    is_current: bool
    version: Optional[ModelVersionResponse] = None
    model_config = ConfigDict(from_attributes=True)

class ModelComparisonRequest(BaseModel):
    policy: str = Field(default='balanced', description='balanced, high_recall, low_latency, or custom')
    custom_weights: Optional[Dict[str, float]] = Field(default=None)
    preprocessor_run_id: Optional[str] = Field(default=None)

class ModelSelectionRequest(BaseModel):
    model_version_id: uuid.UUID
    policy: str = Field(default='balanced')
    environment: str = Field(default='production')
    reason: Optional[str] = Field(default=None)

class ModelRollbackRequest(BaseModel):
    target_version_id: Optional[uuid.UUID] = Field(default=None, description='Optional target version to restore')
    environment: str = Field(default='production')
    reason: Optional[str] = Field(default='Manual operational rollback')
