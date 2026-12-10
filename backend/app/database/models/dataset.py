import enum
from sqlalchemy import Column, String, Integer, Float, Boolean, JSON, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class DatasetStatus(str, enum.Enum):
    PENDING = 'pending'
    PROCESSING = 'processing'
    READY = 'ready'
    FAILED = 'failed'

class DatasetModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'datasets'
    name = Column(String(255), nullable=False, index=True)
    description = Column(String(1000), nullable=True)
    file_path = Column(String(1024), nullable=False)
    file_size_mb = Column(Float, nullable=False, default=0.0)
    format = Column(String(50), nullable=False, default='csv')
    row_count = Column(Integer, nullable=True)
    feature_count = Column(Integer, nullable=True)
    status = Column(Enum(DatasetStatus), nullable=False, default=DatasetStatus.PENDING)
    target_column = Column(String(255), nullable=True)
    is_selected = Column(Boolean, nullable=False, default=False, index=True)
    source_type = Column(String(50), nullable=False, default='manual_upload')
    provenance = Column(JSON, nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    metadata_rel = relationship('DatasetMetadataModel', back_populates='dataset', uselist=False, lazy='selectin', cascade='all, delete-orphan')

class DatasetMetadataModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'dataset_metadata'
    dataset_id = Column(UUID(as_uuid=True), ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False, unique=True)
    column_names = Column(JSON, nullable=True)
    column_types = Column(JSON, nullable=True)
    summary_statistics = Column(JSON, nullable=True)
    class_distribution = Column(JSON, nullable=True)
    missing_values_count = Column(JSON, nullable=True)
    infinite_values_count = Column(JSON, nullable=True)
    duplicate_count = Column(Integer, nullable=False, default=0)
    duplicate_percentage = Column(Float, nullable=False, default=0.0)
    attack_coverage = Column(JSON, nullable=True)
    feature_schema = Column(JSON, nullable=True)
    quality_score = Column(Float, nullable=True)
    dataset = relationship('DatasetModel', back_populates='metadata_rel')
