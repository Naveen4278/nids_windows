import enum
from sqlalchemy import Column, String, Float, JSON, ForeignKey, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class SelectionActionType(str, enum.Enum):
    AUTOMATIC_SELECTION = 'automatic_selection'
    MANUAL_ACTIVATION = 'manual_activation'
    ROLLBACK = 'rollback'

class ModelSelectionHistoryModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'model_selection_history'
    policy = Column(String(100), nullable=False, default='balanced')
    policy_weights = Column(JSON, nullable=True)
    selected_model_version_id = Column(UUID(as_uuid=True), ForeignKey('model_versions.id', ondelete='CASCADE'), nullable=False)
    previous_model_version_id = Column(UUID(as_uuid=True), ForeignKey('model_versions.id', ondelete='SET NULL'), nullable=True)
    selection_score = Column(Float, nullable=False, default=0.0)
    explanation = Column(JSON, nullable=True)
    candidate_rankings = Column(JSON, nullable=True)
    environment = Column(String(50), nullable=False, default='production')
    action_type = Column(String(50), nullable=False, default='automatic_selection')
    selected_version = relationship('ModelVersionModel', foreign_keys=[selected_model_version_id], lazy='selectin')
    previous_version = relationship('ModelVersionModel', foreign_keys=[previous_model_version_id], lazy='selectin')
