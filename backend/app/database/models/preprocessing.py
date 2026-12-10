import enum
from sqlalchemy import Column, String, Float, Integer, Boolean, JSON, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class PreprocessingStatus(str, enum.Enum):
    QUEUED = 'queued'
    PROCESSING = 'processing'
    COMPLETED = 'completed'
    FAILED = 'failed'

class PreprocessingRunModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'preprocessing_runs'
    dataset_id = Column(UUID(as_uuid=True), ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False, index=True)
    scaler_type = Column(String(50), nullable=False, default='standard')
    encoding_type = Column(String(50), nullable=False, default='onehot')
    imputation_strategy = Column(String(50), nullable=False, default='median')
    target_mode = Column(String(50), nullable=False, default='binary')
    feature_selection_strategy = Column(String(50), nullable=False, default='variance_threshold')
    imbalance_strategy = Column(String(50), nullable=False, default='class_weight')
    train_ratio = Column(Float, nullable=False, default=0.7)
    val_ratio = Column(Float, nullable=False, default=0.15)
    test_ratio = Column(Float, nullable=False, default=0.15)
    output_tensor_path = Column(String(1024), nullable=True)
    output_parquet_dir = Column(String(1024), nullable=True)
    preprocessor_artifact_path = Column(String(1024), nullable=True)
    feature_names = Column(JSON, nullable=True)
    feature_count_out = Column(Integer, nullable=True)
    train_records_count = Column(Integer, nullable=True)
    val_records_count = Column(Integer, nullable=True)
    test_records_count = Column(Integer, nullable=True)
    class_distribution_out = Column(JSON, nullable=True)
    leakage_check_passed = Column(Boolean, nullable=False, default=True)
    metadata_summary = Column(JSON, nullable=True)
    status = Column(Enum(PreprocessingStatus), nullable=False, default=PreprocessingStatus.QUEUED)
    error_message = Column(String(1024), nullable=True)
    dataset = relationship('DatasetModel', lazy='selectin')
