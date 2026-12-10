from sqlalchemy import Column, String, Float, Boolean, Integer, DateTime, func, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class DetectionEventModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'detection_events'
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    source_ip = Column(String(45), nullable=False, index=True)
    destination_ip = Column(String(45), nullable=False, index=True)
    source_port = Column(Integer, nullable=True)
    destination_port = Column(Integer, nullable=True)
    protocol = Column(String(10), nullable=False, default='TCP')
    packet_length = Column(Integer, nullable=True)
    flow_duration = Column(Float, nullable=True)
    is_attack = Column(Boolean, nullable=False, default=False, index=True)
    prediction_label = Column(String(100), nullable=False, default='BENIGN')
    attack_category = Column(String(100), nullable=True)
    confidence = Column(Float, nullable=False, default=1.0)
    inference_latency_ms = Column(Float, nullable=False, default=0.0)
    model_version_id = Column(UUID(as_uuid=True), ForeignKey('model_versions.id', ondelete='SET NULL'), nullable=True)
    __table_args__ = (Index('idx_detection_timestamp_attack', 'timestamp', 'is_attack'),)
