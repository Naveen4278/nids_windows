from sqlalchemy import Column, Float, Boolean, String, DateTime, func
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class SystemMetricModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'system_metrics'
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    cpu_percent = Column(Float, nullable=False)
    ram_used_gb = Column(Float, nullable=False)
    ram_total_gb = Column(Float, nullable=False)
    ram_percent = Column(Float, nullable=False)
    disk_free_gb = Column(Float, nullable=False)
    disk_total_gb = Column(Float, nullable=False)
    disk_percent = Column(Float, nullable=False)
    mps_available = Column(Boolean, nullable=False, default=False)
    active_device = Column(String(50), nullable=False, default='cpu')
