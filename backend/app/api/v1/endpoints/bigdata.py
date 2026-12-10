import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from backend.app.bigdata.facade import big_data_facade
from backend.app.bigdata.kafka_engine import kafka_producer
from backend.app.bigdata.spark_engine import spark_streaming_engine, SparkSchemaDefinition
from backend.app.bigdata.hdfs_storage import hdfs_lake_manager
from backend.app.database.session import get_db
from sqlalchemy.ext.asyncio import AsyncSession
router = APIRouter()

class KafkaPublishRequest(BaseModel):
    flow: Dict[str, Any] = Field(..., description='Flow record dictionary to publish')
    topic: Optional[str] = Field(None, description='Target Kafka topic (defaults to nids.events.raw)')

class SparkTransformRequest(BaseModel):
    flows: List[Dict[str, Any]] = Field(..., description='List of network flows to process in micro-batch')
    persist_hdfs: bool = Field(True, description='Whether to write transformed results to HDFS processed tier')

class ArchiveCompactionRequest(BaseModel):
    retention_days: int = Field(30, ge=1, le=365, description='Retention age threshold for archiving')

@router.get('/status')
async def get_bigdata_status():
    return big_data_facade.get_composite_status()

@router.post('/kafka/publish')
async def publish_kafka_message(payload: KafkaPublishRequest):
    success, result = await kafka_producer.publish_flow(payload.flow, topic=payload.topic)
    if not success:
        return {'status': 'routed_to_dlq' if 'Validation' in result.get('error', '') else 'failed', 'topic': payload.topic or 'nids.events.raw', 'result': result}
    return {'status': 'published', 'topic': payload.topic or 'nids.events.raw', 'payload': result}

@router.get('/kafka/messages')
async def get_kafka_recent_messages(limit: int=Query(50, ge=1, le=200)):
    return {'messages': kafka_producer.get_buffered_messages(limit=limit), 'stats': kafka_producer.get_stats()}

@router.get('/kafka/dlq')
async def get_kafka_dlq_messages(limit: int=Query(50, ge=1, le=200)):
    return {'dlq_messages': kafka_producer.get_dlq_messages(limit=limit), 'total_dlq': kafka_producer.total_dlq}

@router.get('/spark/schema')
async def get_spark_schema():
    return SparkSchemaDefinition.get_flow_schema_json()

@router.post('/spark/transform')
async def execute_spark_transformation(payload: SparkTransformRequest, db: AsyncSession=Depends(get_db)):
    if not payload.flows:
        raise HTTPException(status_code=400, detail='Flows list cannot be empty.')
    result = await big_data_facade.process_spark_batch(flows=payload.flows, persist_hdfs=payload.persist_hdfs)
    return result

@router.get('/hdfs/stats')
async def get_hdfs_storage_stats():
    return hdfs_lake_manager.get_lake_stats()

@router.get('/hdfs/processed')
async def read_hdfs_processed_records(limit: int=Query(50, ge=1, le=500)):
    df = hdfs_lake_manager.read_processed_events(limit=limit)
    if df.empty:
        return {'count': 0, 'records': []}
    return {'count': len(df), 'columns': list(df.columns), 'records': df.to_dict(orient='records')}

@router.post('/hdfs/archive')
async def trigger_hdfs_compaction(payload: ArchiveCompactionRequest=ArchiveCompactionRequest()):
    result = hdfs_lake_manager.compact_to_archive(retention_days=payload.retention_days)
    return result
