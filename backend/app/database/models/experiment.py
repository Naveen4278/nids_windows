from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class ExperimentModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'experiments'
    name = Column(String(255), nullable=False, index=True)
    description = Column(String(1000), nullable=True)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey('datasets.id', ondelete='SET NULL'), nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    status = Column(String(50), nullable=False, default='active')
    notes = Column(String(2048), nullable=True)
