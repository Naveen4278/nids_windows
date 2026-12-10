import uuid
import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, ConfigDict
from backend.app.database.models.system_log import SystemLogLevel

class SystemLogCreate(BaseModel):
    level: SystemLogLevel = SystemLogLevel.INFO
    component: str = 'core'
    message: str
    context: Optional[Dict[str, Any]] = None

class SystemLogResponse(BaseModel):
    id: uuid.UUID
    timestamp: datetime.datetime
    level: SystemLogLevel
    component: str
    message: str
    context: Optional[Dict[str, Any]] = None
    user_id: Optional[uuid.UUID] = None
    model_config = ConfigDict(from_attributes=True)
