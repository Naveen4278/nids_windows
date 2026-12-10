import uuid
import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict

class ExperimentCreate(BaseModel):
    name: str = Field(..., max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    dataset_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None

class ExperimentResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    dataset_id: Optional[uuid.UUID] = None
    created_by: Optional[uuid.UUID] = None
    status: str
    notes: Optional[str] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)
