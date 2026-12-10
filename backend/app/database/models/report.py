import enum
from sqlalchemy import Column, String, Integer, JSON, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class ReportCategory(str, enum.Enum):
    INCIDENT_SUMMARY = 'incident_summary'
    MODEL_AUDIT = 'model_audit'
    COMPLIANCE = 'compliance'

class ReportFormat(str, enum.Enum):
    PDF = 'pdf'
    CSV = 'csv'
    JSON = 'json'

class ReportModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'reports'
    title = Column(String(255), nullable=False)
    category = Column(Enum(ReportCategory), nullable=False, default=ReportCategory.INCIDENT_SUMMARY)
    format = Column(Enum(ReportFormat), nullable=False, default=ReportFormat.PDF)
    file_path = Column(String(1024), nullable=False)
    file_size_kb = Column(Integer, nullable=False, default=0)
    generated_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    parameters = Column(JSON, nullable=True)
    status = Column(String(50), nullable=False, default='ready')
