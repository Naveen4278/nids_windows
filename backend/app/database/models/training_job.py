import enum
from sqlalchemy import Column, String, Float, JSON, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class JobExecutionStatus(str, enum.Enum):
    QUEUED = 'queued'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'

class TrainingJobModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'training_jobs'
    name = Column(String(255), nullable=False)
    experiment_id = Column(UUID(as_uuid=True), ForeignKey('experiments.id', ondelete='SET NULL'), nullable=True)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey('datasets.id', ondelete='SET NULL'), nullable=True)
    model_id = Column(UUID(as_uuid=True), ForeignKey('models.id', ondelete='SET NULL'), nullable=True)
    status = Column(Enum(JobExecutionStatus), nullable=False, default=JobExecutionStatus.QUEUED)
    progress = Column(Float, nullable=False, default=0.0)
    current_stage = Column(String(255), nullable=True)
    hyperparameters = Column(JSON, nullable=True)
    epoch_logs = Column(JSON, nullable=True)
    error_message = Column(String(2048), nullable=True)
    hardware_snapshot = Column(JSON, nullable=True)
