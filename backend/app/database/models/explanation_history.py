import enum
from sqlalchemy import Column, String, Float, JSON, Enum, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class ExplanationType(str, enum.Enum):
    GLOBAL = 'global'
    LOCAL = 'local'

class ModelExplanationHistoryModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'model_explanation_history'
    model_version_id = Column(UUID(as_uuid=True), ForeignKey('model_versions.id', ondelete='CASCADE'), nullable=False)
    prediction_id = Column(UUID(as_uuid=True), ForeignKey('predictions.id', ondelete='SET NULL'), nullable=True)
    explanation_type = Column(Enum(ExplanationType), nullable=False, default=ExplanationType.GLOBAL)
    baseline_value = Column(Float, nullable=False, default=0.0)
    output_value = Column(Float, nullable=False, default=0.0)
    feature_attributions = Column(JSON, nullable=False)
    sample_features = Column(JSON, nullable=True)
    summary_notes = Column(String(1024), nullable=True)
    model_version = relationship('ModelVersionModel')
    prediction = relationship('PredictionModel')
