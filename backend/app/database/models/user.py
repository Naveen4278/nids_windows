import enum
from sqlalchemy import Column, String, Boolean, Enum
from backend.app.database.base import Base, UUIDMixin, TimestampMixin

class UserRole(str, enum.Enum):
    ADMIN = 'admin'
    ANALYST = 'analyst'
    VIEWER = 'viewer'

class UserModel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'users'
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.ANALYST)
    is_active = Column(Boolean, nullable=False, default=True)
