import asyncio
import datetime
import json
import uuid
import time
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field, field_validator
from backend.app.bigdata.config import bigdata_config
from backend.app.logging_config import logger
try:
    import aiokafka
    AIOKAFKA_AVAILABLE = True
except ImportError:
    AIOKAFKA_AVAILABLE = False

class KafkaFlowMessage(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=lambda: datetime.datetime.utcnow().isoformat())
    source_ip: str
    destination_ip: str
    source_port: int = Field(..., ge=0, le=65535)
    destination_port: int = Field(..., ge=0, le=65535)
    protocol: str
    packet_length: int = Field(default=1024, ge=0)
    flow_duration: float = Field(default=1.0, ge=0.0)
    features: Dict[str, Any] = Field(default_factory=dict)

    @field_validator('protocol')
    @classmethod
    def validate_protocol(cls, v: str) -> str:
        v_upper = v.upper()
        if v_upper not in {'TCP', 'UDP', 'ICMP', 'IGMP', 'GRE', 'ESP', 'OTHER'}:
            return 'OTHER'
        return v_upper

class NIDSKafkaProducer:

    def __init__(self, bootstrap_servers: Optional[str]=None):
        self.bootstrap_servers = bootstrap_servers or bigdata_config.KAFKA_BOOTSTRAP_SERVERS
        self._producer: Optional[Any] = None
        self._is_connected = False
        self._local_buffer: List[Dict[str, Any]] = []
        self._dlq_buffer: List[Dict[str, Any]] = []
        self.total_published = 0
        self.total_failed = 0
        self.total_dlq = 0

    async def start(self) -> bool:
        if not AIOKAFKA_AVAILABLE:
            logger.info('aiokafka not installed; Kafka producer running in resilient local buffer mode.')
            return False
        try:
            self._producer = aiokafka.AIOKafkaProducer(bootstrap_servers=self.bootstrap_servers, client_id=bigdata_config.KAFKA_CLIENT_ID, request_timeout_ms=2000, retry_backoff_ms=bigdata_config.KAFKA_RETRY_BACKOFF_MS)
            await asyncio.wait_for(self._producer.start(), timeout=2.5)
            self._is_connected = True
            logger.info(f'Connected to Kafka broker at {self.bootstrap_servers}')
            return True
        except Exception as e:
            self._is_connected = False
            self._producer = None
            logger.info(f'Kafka broker at {self.bootstrap_servers} unreachable ({e}). Operating in resilient local emulation mode.')
            return False

    async def stop(self) -> None:
        if self._producer and self._is_connected:
            try:
                await self._producer.stop()
            except Exception:
                pass
            self._is_connected = False

    async def publish_flow(self, flow_data: Dict[str, Any], topic: Optional[str]=None) -> Tuple[bool, Dict[str, Any]]:
        topic = topic or bigdata_config.KAFKA_RAW_TOPIC
        try:
            validated = KafkaFlowMessage(source_ip=str(flow_data.get('source_ip', flow_data.get('src_ip', '192.168.1.100'))), destination_ip=str(flow_data.get('destination_ip', flow_data.get('dst_ip', '10.0.0.1'))), source_port=int(flow_data.get('source_port', flow_data.get('src_port', 40000))), destination_port=int(flow_data.get('destination_port', flow_data.get('dst_port', 80))), protocol=str(flow_data.get('protocol', 'TCP')), packet_length=int(flow_data.get('packet_length', flow_data.get('totlen', 1024))), flow_duration=float(flow_data.get('flow_duration', flow_data.get('dur', 1.0))), features=flow_data)
            payload = validated.model_dump()
        except Exception as val_err:
            self.route_to_dlq(flow_data, reason=f'Validation failed: {str(val_err)}')
            return (False, {'error': 'Validation failed', 'detail': str(val_err)})
        payload_bytes = json.dumps(payload).encode('utf-8')
        if self._is_connected and self._producer:
            for attempt in range(1, bigdata_config.KAFKA_MAX_RETRIES + 1):
                try:
                    await self._producer.send_and_wait(topic, payload_bytes)
                    self.total_published += 1
                    return (True, payload)
                except Exception as ex:
                    if attempt == bigdata_config.KAFKA_MAX_RETRIES:
                        logger.error(f'Kafka send failed after {attempt} retries: {ex}')
                        self.route_to_dlq(payload, reason=f'Delivery failure: {str(ex)}')
                        self.total_failed += 1
                        return (False, {'error': str(ex)})
                    await asyncio.sleep(bigdata_config.KAFKA_RETRY_BACKOFF_MS / 1000.0)
        self._local_buffer.append({'topic': topic, 'payload': payload, 'published_at': time.time()})
        if len(self._local_buffer) > 5000:
            self._local_buffer.pop(0)
        self.total_published += 1
        return (True, payload)

    def route_to_dlq(self, raw_message: Dict[str, Any], reason: str) -> None:
        dlq_entry = {'dlq_id': str(uuid.uuid4()), 'timestamp': datetime.datetime.utcnow().isoformat(), 'reason': reason, 'raw_payload': raw_message}
        self._dlq_buffer.append(dlq_entry)
        if len(self._dlq_buffer) > 1000:
            self._dlq_buffer.pop(0)
        self.total_dlq += 1
        logger.warning(f'Message routed to DLQ ({reason})')

    def get_stats(self) -> Dict[str, Any]:
        return {'broker': self.bootstrap_servers, 'is_connected': self._is_connected, 'mode': 'live_broker' if self._is_connected else 'local_emulation', 'total_published': self.total_published, 'total_failed': self.total_failed, 'total_dlq': self.total_dlq, 'buffer_depth': len(self._local_buffer), 'dlq_depth': len(self._dlq_buffer)}

    def get_buffered_messages(self, limit: int=50) -> List[Dict[str, Any]]:
        return self._local_buffer[-limit:]

    def get_dlq_messages(self, limit: int=50) -> List[Dict[str, Any]]:
        return self._dlq_buffer[-limit:]

class NIDSKafkaConsumer:

    def __init__(self, topic: Optional[str]=None, group_id: Optional[str]=None):
        self.topic = topic or bigdata_config.KAFKA_RAW_TOPIC
        self.group_id = group_id or bigdata_config.KAFKA_CONSUMER_GROUP
        self._consumer: Optional[Any] = None
        self._is_running = False
        self.total_consumed = 0

    async def start(self) -> bool:
        if not AIOKAFKA_AVAILABLE:
            return False
        try:
            self._consumer = aiokafka.AIOKafkaConsumer(self.topic, bootstrap_servers=bigdata_config.KAFKA_BOOTSTRAP_SERVERS, group_id=self.group_id, auto_offset_reset='latest', enable_auto_commit=True, request_timeout_ms=2000)
            await asyncio.wait_for(self._consumer.start(), timeout=2.5)
            self._is_running = True
            logger.info(f'Kafka consumer started for topic {self.topic} (group: {self.group_id})')
            return True
        except Exception:
            self._is_running = False
            self._consumer = None
            return False

    async def stop(self) -> None:
        if self._consumer and self._is_running:
            try:
                await self._consumer.stop()
            except Exception:
                pass
            self._is_running = False

    def get_stats(self) -> Dict[str, Any]:
        return {'topic': self.topic, 'group_id': self.group_id, 'is_running': self._is_running, 'total_consumed': self.total_consumed}
kafka_producer = NIDSKafkaProducer()
