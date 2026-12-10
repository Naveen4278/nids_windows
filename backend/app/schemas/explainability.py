import uuid
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field, ConfigDict

class FeatureImportanceItem(BaseModel):
    rank: int
    feature_name: str
    importance_score: float
    mean_abs_shap: float

class GlobalImportanceRequest(BaseModel):
    model_version_id: Optional[uuid.UUID] = None
    max_background_samples: int = Field(default=50, ge=10, le=200)

class GlobalImportanceResponse(BaseModel):
    model_version_id: str
    model_name: str
    architecture: str
    version_string: str
    total_features_analyzed: int
    baseline_value: float
    global_feature_importance: List[FeatureImportanceItem]

class FeatureContributionItem(BaseModel):
    feature_name: str
    feature_value: float
    contribution: float
    direction: str
    absolute_impact: float

class LocalExplanationRequest(BaseModel):
    flow_input: Dict[str, Any] = Field(default_factory=dict)
    model_version_id: Optional[uuid.UUID] = None
    prediction_id: Optional[uuid.UUID] = None

class LocalExplanationResponse(BaseModel):
    model_version_id: str
    model_name: str
    architecture: str
    prediction_id: Optional[str] = None
    base_value: float
    output_value: float
    predicted_probability: float
    top_features_pushing_attack: List[FeatureContributionItem]
    top_features_pushing_normal: List[FeatureContributionItem]
    all_contributions: List[FeatureContributionItem]

class ExplanationHistoryItem(BaseModel):
    id: str
    model_version_id: str
    model_name: str
    version_string: str
    explanation_type: str
    baseline_value: float
    output_value: float
    feature_count: int
    summary_notes: Optional[str] = None
    created_at: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)
