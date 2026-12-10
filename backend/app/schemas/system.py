from pydantic import BaseModel, Field
from typing import Optional

class SystemSettingsResponse(BaseModel):
    ram_limit_percent: float = Field(..., description='Maximum Host RAM Ceiling (%)')
    storage_quota_gb: float = Field(..., description='Maximum storage allocation for data/ in GB')
    min_free_disk_gb: float = Field(..., description='Minimum free disk space required on host in GB')
    accelerator_device: str = Field(..., description='Active compute device (mps, cpu, auto)')
    mps_cache_clearance: str = Field(..., description='Automatic MPS cache clearance (enabled/disabled)')
    confidence_threshold: float = Field(..., description='Malicious detection confidence trigger threshold')
    retention_days: int = Field(..., description='Telemetry and event log retention period in days')
    database_url: str = Field(..., description='Database connection URL (sanitized)')
    database_connected: bool = Field(..., description='PostgreSQL connectivity status')
    environment: str = Field(..., description='Application environment')
    version: str = Field(..., description='Application version')

class SystemSettingsUpdate(BaseModel):
    ram_limit_percent: Optional[float] = Field(None, ge=10.0, le=99.0)
    storage_quota_gb: Optional[float] = Field(None, ge=1.0, le=1000.0)
    min_free_disk_gb: Optional[float] = Field(None, ge=0.5, le=100.0)
    accelerator_device: Optional[str] = None
    mps_cache_clearance: Optional[str] = None
    confidence_threshold: Optional[float] = Field(None, ge=0.01, le=1.0)
    retention_days: Optional[int] = Field(None, ge=1, le=365)
