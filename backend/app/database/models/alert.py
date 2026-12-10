import enum
from sqlalchemy import Column, String, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class AlertSeverity(str, enum.Enum):
    CRITICAL = 'critical'
    HIGH = 'high'
    MEDIUM = 'medium'
    LOW = 'low'

class AlertStatus(str, enum.Enum):
    NEW = 'new'
    ACKNOWLEDGED = 'acknowledged'
    RESOLVED = 'resolved'

class AlertModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'alerts'
    detection_event_id = Column(UUID(as_uuid=True), ForeignKey('detection_events.id', ondelete='CASCADE'), nullable=False)
    title = Column(String(255), nullable=False)
    severity = Column(Enum(AlertSeverity), nullable=False, default=AlertSeverity.HIGH)
    status = Column(Enum(AlertStatus), nullable=False, default=AlertStatus.NEW)
    assigned_to = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    notes = Column(String(2048), nullable=True)
