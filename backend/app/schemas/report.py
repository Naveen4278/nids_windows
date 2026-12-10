import uuid
import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from backend.app.database.models.report import ReportCategory, ReportFormat

class ReportGenerateRequest(BaseModel):
    title: str = Field(..., max_length=255)
    category: ReportCategory = ReportCategory.INCIDENT_SUMMARY
    format: ReportFormat = ReportFormat.PDF
    parameters: Optional[Dict[str, Any]] = None

class ReportResponse(BaseModel):
    id: uuid.UUID
    title: str
    category: ReportCategory
    format: ReportFormat
    file_path: str
    file_size_kb: int
    generated_by: Optional[uuid.UUID] = None
    parameters: Optional[Dict[str, Any]] = None
    status: str
    created_at: datetime.datetime
    updated_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)
