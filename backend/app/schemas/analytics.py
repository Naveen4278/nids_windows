from typing import Dict, List, Any, Optional
from pydantic import BaseModel

class AttackDistribution(BaseModel):
    category: str
    count: int
    percentage: float

class ProtocolBreakdown(BaseModel):
    protocol: str
    count: int

class TopAttackerEntity(BaseModel):
    ip: str
    attacks: int
    primary_type: str
    location: str

class HourlyTrendPoint(BaseModel):
    hour: str
    count: int

class DetectionSummary(BaseModel):
    total_events: int
    benign_count: int
    attack_count: int
    threat_ratio: float
    avg_latency_ms: float
    attack_breakdown: List[AttackDistribution]
    protocol_breakdown: List[ProtocolBreakdown]
    top_attackers: List[TopAttackerEntity] = []
    hourly_trend: List[HourlyTrendPoint] = []
    recent_activity: List[Dict[str, Any]] = []
