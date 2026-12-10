import uuid
import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class PacketFlowInput(BaseModel):
    source_ip: str = Field(..., examples=['192.168.1.50'])
    destination_ip: str = Field(..., examples=['10.0.0.1'])
    source_port: int = Field(default=443)
    source_ip: str = Field(default='192.168.1.105')
    destination_ip: str = Field(default='10.0.0.1')
    source_port: int = Field(default=49152)
    destination_port: int = Field(default=80)
    protocol: str = Field(default='TCP')
    packet_length: int = Field(default=1024)
    flow_duration: float = Field(default=12.5)
    packet_length: int = Field(default=512)
    flow_duration: float = Field(default=1.5)
    features: Optional[Dict[str, float]] = None
    model_version_id: Optional[uuid.UUID] = None

class DetectionResult(BaseModel):
    id: uuid.UUID
    timestamp: datetime.datetime
    source_ip: str
    destination_ip: str
    protocol: str
    is_attack: bool
    prediction_label: str
    attack_category: Optional[str] = None
    confidence: float
    inference_latency_ms: float
    model_version: Optional[str] = None

class BatchDetectionRequest(BaseModel):
    packets: List[PacketFlowInput]

class FlowPredictionResponse(BaseModel):
    prediction_id: str
    detection_event_id: Optional[str] = None
    alert_id: Optional[str] = None
    timestamp: str
    source_ip: str
    destination_ip: str
    source_port: int
    destination_port: int
    protocol: str
    packet_length: int
    flow_duration: float
    is_attack: bool
    prediction_label: str
    attack_category: Optional[str] = None
    confidence: float
    confidence_scores: Optional[List[float]] = None
    inference_latency_ms: float
    model_name: str
    model_architecture: str
    model_version_id: str
    version_string: str

class BatchCsvPredictionResponse(BaseModel):
    batch_id: str
    total_samples: int
    normal_samples: int
    attack_samples: int
    attack_rate_percent: float
    attack_category_breakdown: Dict[str, int]
    alerts_generated: int
    average_inference_latency_ms: float
    model_version_id: str
    model_name: str
    version_string: str

class PredictionHistoryItem(BaseModel):
    id: str
    timestamp: str
    predicted_label: str
    confidence: float
    inference_time_ms: float
    model_version_id: Optional[str] = None
    version_string: Optional[str] = None
    model_name: Optional[str] = None
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    destination_port: Optional[int] = None
    protocol: Optional[str] = None
    is_attack: bool

class StreamingPushRequest(BaseModel):
    flows: List[Dict[str, Any]]

class StreamingStatusResponse(BaseModel):
    queue_depth: int
    queue_capacity: int
    total_enqueued: int
    total_processed: int
    total_attacks_detected: int
    total_alerts_generated: int
    throughput_flows_per_sec: float
    average_latency_ms: float
    active_subscribers_count: int
    simulator: Dict[str, Any]

class SimulatorControlRequest(BaseModel):
    rate_per_second: int = Field(default=5, ge=1, le=50)
    attack_ratio: float = Field(default=0.25, ge=0.0, le=1.0)
    mode: str = Field(default='mixed', description='mixed, benign_only, or attack_heavy')

class SimulatorStatusResponse(BaseModel):
    is_running: bool
    rate_per_second: int
    attack_ratio: float
    mode: str
    total_generated: int
    attacks_generated: int
    label: str
    safety_notice: str
