from typing import Dict, Any, List
from pydantic import BaseModel
from backend.app.schemas.health import SystemHealthResponse

class DashboardStatsResponse(BaseModel):
    total_datasets: int
    total_models: int
    active_model_name: str
    active_model_accuracy: float = 89.0
    total_inspected_flows: int
    total_attacks_detected: int
    threat_ratio_percent: float
    average_latency_ms: float
    active_alerts_count: int
    hardware_status: str
    storage_used_mb: float
    storage_quota_gb: float
    host_ram_used_gb: float
    host_ram_total_gb: float
