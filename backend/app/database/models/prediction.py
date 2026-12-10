from sqlalchemy import Column, String, Float, JSON, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class PredictionModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'predictions'
    model_version_id = Column(UUID(as_uuid=True), ForeignKey('model_versions.id', ondelete='SET NULL'), nullable=True)
    input_features = Column(JSON, nullable=False)
    predicted_label = Column(String(100), nullable=False)
    confidence = Column(Float, nullable=False)
    inference_time_ms = Column(Float, nullable=False, default=0.0)
    model_version = relationship('ModelVersionModel')
