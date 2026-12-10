import enum
from sqlalchemy import Column, String, DateTime, func, JSON, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, UUIDMixin

class SystemLogLevel(str, enum.Enum):
    INFO = 'INFO'
    WARNING = 'WARNING'
    ERROR = 'ERROR'
    CRITICAL = 'CRITICAL'

class SystemLogModel(Base, UUIDMixin):
    __tablename__ = 'system_logs'
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    level = Column(Enum(SystemLogLevel), nullable=False, default=SystemLogLevel.INFO)
    component = Column(String(100), nullable=False, default='core')
    message = Column(String(2048), nullable=False)
    context = Column(JSON, nullable=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
