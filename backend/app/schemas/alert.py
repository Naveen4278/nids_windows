import uuid
import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from backend.app.database.models.alert import AlertSeverity, AlertStatus

class AlertResponse(BaseModel):
    id: uuid.UUID
    detection_event_id: uuid.UUID
    title: str
    severity: AlertSeverity
    status: AlertStatus
    assigned_to: Optional[uuid.UUID] = None
    notes: Optional[str] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)

class AlertUpdate(BaseModel):
    status: Optional[AlertStatus] = None
    notes: Optional[str] = None
    assigned_to: Optional[uuid.UUID] = None
