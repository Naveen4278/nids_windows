import enum
import datetime
from sqlalchemy import Column, String, Float, JSON, Enum, Boolean, ForeignKey, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class ModelCategory(str, enum.Enum):
    MACHINE_LEARNING = 'machine_learning'
    DEEP_LEARNING = 'deep_learning'

class ModelStatus(str, enum.Enum):
    CANDIDATE = 'candidate'
    ACTIVE = 'active'
    ARCHIVED = 'archived'

class ModelEntity(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'models'
    name = Column(String(255), nullable=False, unique=True, index=True)
    category = Column(Enum(ModelCategory), nullable=False, default=ModelCategory.DEEP_LEARNING)
    architecture = Column(String(100), nullable=False)
    framework = Column(String(50), nullable=False, default='pytorch')
    description = Column(String(1000), nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    versions = relationship('ModelVersionModel', back_populates='model', lazy='selectin', cascade='all, delete-orphan')

class ModelVersionModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'model_versions'
    model_id = Column(UUID(as_uuid=True), ForeignKey('models.id', ondelete='CASCADE'), nullable=False)
    version_string = Column(String(50), nullable=False)
    artifact_path = Column(String(1024), nullable=False)
    sha256_checksum = Column(String(64), nullable=True)
    file_size_mb = Column(Float, nullable=False, default=0.0)
    hyperparameters = Column(JSON, nullable=True)
    status = Column(Enum(ModelStatus), nullable=False, default=ModelStatus.CANDIDATE)
    model = relationship('ModelEntity', back_populates='versions')
    metrics = relationship('ModelMetricModel', back_populates='version', uselist=False, lazy='selectin', cascade='all, delete-orphan')
    active_assignments = relationship('ActiveModelModel', back_populates='version')

class ModelMetricModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'model_metrics'
    model_version_id = Column(UUID(as_uuid=True), ForeignKey('model_versions.id', ondelete='CASCADE'), nullable=False, unique=True)
    accuracy = Column(Float, nullable=False, default=0.0)
    precision = Column(Float, nullable=False, default=0.0)
    recall = Column(Float, nullable=False, default=0.0)
    f1_score = Column(Float, nullable=False, default=0.0)
    auc_roc = Column(Float, nullable=True)
    latency_ms = Column(Float, nullable=False, default=0.0)
    confusion_matrix = Column(JSON, nullable=True)
    per_class_metrics = Column(JSON, nullable=True)
    test_dataset_id = Column(UUID(as_uuid=True), ForeignKey('datasets.id', ondelete='SET NULL'), nullable=True)
    version = relationship('ModelVersionModel', back_populates='metrics')

class ActiveModelModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'active_models'
    model_version_id = Column(UUID(as_uuid=True), ForeignKey('model_versions.id', ondelete='CASCADE'), nullable=False)
    environment = Column(String(50), nullable=False, default='production')
    activated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    activated_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    is_current = Column(Boolean, nullable=False, default=True)
    version = relationship('ModelVersionModel', back_populates='active_assignments', lazy='selectin')
