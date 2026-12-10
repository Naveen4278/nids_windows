import uuid
import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, ConfigDict

class TrainingJobRequest(BaseModel):
    name: str = Field(..., max_length=255)
    dataset_id: Optional[uuid.UUID] = None
    architecture: str = Field(default='MLP', description='MLP, 1D-CNN, or Random Forest')
    framework: str = Field(default='pytorch')
    epochs: int = Field(default=10, ge=1, le=100)
    batch_size: int = Field(default=64, ge=8, le=512)
    learning_rate: float = Field(default=0.001, gt=0)
    hyperparameters: Optional[Dict[str, Any]] = None

class MLTrainingRequest(BaseModel):
    name: str = Field(..., max_length=255, description='Model display name')
    preprocessing_run_id: uuid.UUID = Field(..., description='ID of preprocessed data run')
    algorithm: str = Field(default='random_forest', description='Classical algorithm: decision_tree, random_forest, gradient_boosting, or mlp')
    tune_hyperparameters: bool = Field(default=False, description='Enable 3-fold Stratified K-Fold search')
    hyperparameters: Optional[Dict[str, Any]] = Field(default=None, description='Custom hyperparameter overrides')
    version_string: str = Field(default='v1.0.0', description='Semantic model version')
    description: Optional[str] = Field(default=None, description='Optional training job description')
    experiment_id: Optional[uuid.UUID] = Field(default=None, description='Optional experiment tracking ID')

class MLTrainingMetricsResponse(BaseModel):
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    macro_f1: float
    weighted_f1: float
    auc_roc: Optional[float] = None
    latency_ms: float
    training_time_seconds: float
    confusion_matrix: Optional[Any] = None
    per_class_metrics: Optional[Dict[str, Any]] = None
    verified: bool = True
    artifact_path: str
    file_size_mb: float = 0.0
    sha256_checksum: Optional[str] = None
    best_params: Optional[Dict[str, Any]] = None

class DLTrainingRequest(BaseModel):
    name: str = Field(..., max_length=255, description='Model display name')
    preprocessing_run_id: uuid.UUID = Field(..., description='ID of preprocessed data run')
    architecture: str = Field(default='cnn_lstm', description="Deep learning architecture: 'cnn_lstm' or 'cnn_transformer'")
    epochs: int = Field(default=10, ge=1, le=100)
    batch_size: int = Field(default=64, ge=8, le=512)
    learning_rate: float = Field(default=0.001, gt=0)
    seq_len: int = Field(default=5, ge=1, le=50, description='Temporal ordered flow sequence length')
    patience: int = Field(default=4, ge=1, le=20, description='Early stopping patience')
    dropout: float = Field(default=0.2, ge=0.0, le=0.8)
    weight_decay: float = Field(default=0.0001, ge=0.0)
    device_preference: str = Field(default='mps', description="'mps' or 'cpu'")
    version_string: str = Field(default='v1.0.0', description='Semantic model version')
    description: Optional[str] = Field(default=None, description='Optional training description')
    experiment_id: Optional[uuid.UUID] = Field(default=None, description='Optional experiment tracking ID')

class DLTrainingMetricsResponse(BaseModel):
    model_name: str
    architecture: str
    device_used: str
    fallback_to_cpu: bool = False
    version_string: str
    epochs_completed: int
    early_stopped: bool
    best_val_loss: float
    best_val_accuracy: float
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    macro_f1: float
    weighted_f1: float
    auc_roc: Optional[float] = None
    latency_ms: float
    training_time_seconds: float
    epoch_logs: List[Dict[str, Any]] = []
    confusion_matrix: Optional[Any] = None
    per_class_metrics: Optional[Dict[str, Any]] = None
    checkpoint_path: str
    artifact_path: str
    sha256_checksum: Optional[str] = None
    file_size_mb: float = 0.0
    verified: bool = True

class TrainingJobResponse(BaseModel):
    id: uuid.UUID
    name: str
    dataset_id: Optional[uuid.UUID] = None
    model_id: Optional[uuid.UUID] = None
    status: str
    progress: float
    current_stage: Optional[str] = None
    hyperparameters: Optional[Dict[str, Any]] = None
    epoch_logs: Optional[List[Dict[str, Any]]] = None
    error_message: Optional[str] = None
    hardware_snapshot: Optional[Dict[str, Any]] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)
