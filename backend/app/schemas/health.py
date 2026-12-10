from typing import Dict, Any
from pydantic import BaseModel, Field

class RAMHealth(BaseModel):
    total_gb: float
    available_gb: float
    used_gb: float
    percent: float
    is_near_capacity: bool

class DiskHealth(BaseModel):
    total_gb: float
    free_gb: float
    used_gb: float
    percent: float
    has_sufficient_space: bool

class DeepLearningHealth(BaseModel):
    framework: str
    framework_version: str
    mps_available: bool
    mps_built: bool
    cuda_available: bool = False
    active_device: str
    device_name: str

class StorageHealth(BaseModel):
    root_path: str
    total_used_mb: float
    total_used_gb: float
    quota_max_gb: float
    quota_usage_percent: float
    directory_usage_mb: Dict[str, float]

class SystemHealthResponse(BaseModel):
    status: str = Field(description="'healthy' or 'degraded'")
    app_name: str
    version: str
    environment: str
    timestamp: str
    database_connected: bool
    hardware: Dict[str, Any]
    ram: RAMHealth
    disk: DiskHealth
    deep_learning: DeepLearningHealth
    storage: StorageHealth
