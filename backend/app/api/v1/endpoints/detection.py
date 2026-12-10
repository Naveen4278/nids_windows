import io
import csv
import json
import uuid
import datetime
import asyncio
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, Query, HTTPException, UploadFile, File, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select, desc, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.session import get_db
from backend.app.database.models.detection_event import DetectionEventModel
from backend.app.database.models.alert import AlertModel, AlertSeverity, AlertStatus
from backend.app.database.models.prediction import PredictionModel
from backend.app.database.models.model import ModelVersionModel
from backend.app.schemas.detection import PacketFlowInput, DetectionResult, BatchDetectionRequest, FlowPredictionResponse, BatchCsvPredictionResponse, PredictionHistoryItem, StreamingPushRequest, StreamingStatusResponse, SimulatorControlRequest, SimulatorStatusResponse
from backend.app.ml.inference_service import InferenceService
from backend.app.ml.streaming_engine import StreamingIntrusionEngine
from backend.app.bigdata.facade import big_data_facade
router = APIRouter()

@router.post('/predict', response_model=FlowPredictionResponse)
async def predict_single_flow(payload: PacketFlowInput, db: AsyncSession=Depends(get_db)):
    try:
        flow_data = payload.model_dump()
        result = await InferenceService.predict_single_flow(db=db, flow=flow_data, model_version_id=payload.model_version_id, persist=True)
        return FlowPredictionResponse(**result)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Flow prediction failed: {str(e)}')

@router.post('/classify', response_model=DetectionResult)
async def classify_packet(payload: PacketFlowInput, db: AsyncSession=Depends(get_db)):
    flow_data = payload.model_dump()
    result = await InferenceService.predict_single_flow(db=db, flow=flow_data, model_version_id=payload.model_version_id, persist=True)
    return DetectionResult(id=uuid.UUID(result['detection_event_id']) if result.get('detection_event_id') else uuid.uuid4(), timestamp=datetime.datetime.fromisoformat(result['timestamp']), source_ip=result['source_ip'], destination_ip=result['destination_ip'], protocol=result['protocol'], is_attack=result['is_attack'], prediction_label=result['prediction_label'], attack_category=result.get('attack_category'), confidence=result['confidence'], inference_latency_ms=result['inference_latency_ms'], model_version=f"{result['model_name']} ({result['version_string']})")

@router.post('/batch', response_model=List[DetectionResult])
async def classify_batch(payload: BatchDetectionRequest, db: AsyncSession=Depends(get_db)):
    results = []
    for pkt in payload.packets:
        res = await classify_packet(pkt, db)
        results.append(res)
    return results

@router.post('/batch/csv', response_model=BatchCsvPredictionResponse)
async def classify_batch_csv(file: UploadFile=File(...), model_version_id: Optional[uuid.UUID]=Query(None), db: AsyncSession=Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith('.csv'):
        raise HTTPException(status_code=400, detail='Only CSV files (.csv) are accepted for batch flow analysis.')
    contents = await file.read()
    if len(contents) == 0:
        raise HTTPException(status_code=400, detail='Uploaded CSV file is empty.')
    max_batch_bytes = 50 * 1024 * 1024
    if len(contents) > max_batch_bytes:
        raise HTTPException(status_code=413, detail='Batch CSV file exceeds maximum permitted upload limit of 50 MB.')
    try:
        batch_summary = await InferenceService.predict_batch_csv(db=db, csv_bytes=contents, model_version_id=model_version_id, chunk_size=500)
        return BatchCsvPredictionResponse(**batch_summary)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Batch CSV inference failed: {str(e)}')

@router.get('/history', response_model=Dict[str, Any])
async def get_prediction_history(page: int=Query(1, ge=1), page_size: int=Query(25, ge=1, le=100), is_attack: Optional[bool]=Query(None), search: Optional[str]=Query(None), min_confidence: Optional[float]=Query(None, ge=0.0, le=1.0), db: AsyncSession=Depends(get_db)):
    query = select(PredictionModel).options(selectinload(PredictionModel.model_version).selectinload(ModelVersionModel.model)).order_by(desc(PredictionModel.created_at))
    if min_confidence is not None:
        query = query.where(PredictionModel.confidence >= min_confidence)
    result = await db.execute(query.offset((page - 1) * page_size).limit(page_size))
    items = result.scalars().all()
    count_res = await db.execute(select(PredictionModel))
    total_count = len(count_res.scalars().all())
    serialized = []
    for p in items:
        feat = p.input_features or {}
        label = p.predicted_label or 'Normal'
        attack_flag = label not in ['Normal', 'BENIGN', '0']
        if is_attack is not None and attack_flag != is_attack:
            continue
        src_ip = feat.get('source_ip', '—')
        dst_ip = feat.get('destination_ip', '—')
        if search and search.lower() not in f'{src_ip} {dst_ip} {label}'.lower():
            continue
        serialized.append({'id': str(p.id), 'timestamp': p.created_at.isoformat() if p.created_at else datetime.datetime.now().isoformat(), 'predicted_label': label, 'confidence': round(p.confidence, 4), 'inference_time_ms': round(p.inference_time_ms, 3), 'model_version_id': str(p.model_version_id) if p.model_version_id else None, 'version_string': p.model_version.version_string if p.model_version else None, 'model_name': p.model_version.model.name if p.model_version and p.model_version.model else None, 'source_ip': str(src_ip), 'destination_ip': str(dst_ip), 'destination_port': int(feat.get('destination_port') or feat.get('dst_port') or 80), 'protocol': str(feat.get('protocol') or 'TCP'), 'is_attack': attack_flag})
    return {'page': page, 'page_size': page_size, 'total': total_count, 'items': serialized}

@router.get('/events', response_model=List[DetectionResult])
async def list_detection_events(limit: int=Query(50, ge=1, le=200), is_attack: Optional[bool]=None, source_ip: Optional[str]=None, db: AsyncSession=Depends(get_db)):
    query = select(DetectionEventModel)
    if is_attack is not None:
        query = query.where(DetectionEventModel.is_attack == is_attack)
    if source_ip:
        query = query.where(DetectionEventModel.source_ip == source_ip)
    result = await db.execute(query.order_by(desc(DetectionEventModel.timestamp)).limit(limit))
    events = result.scalars().all()
    return [DetectionResult(id=e.id, timestamp=e.timestamp, source_ip=e.source_ip, destination_ip=e.destination_ip, protocol=e.protocol, is_attack=e.is_attack, prediction_label=e.prediction_label, attack_category=e.attack_category, confidence=e.confidence, inference_latency_ms=e.inference_latency_ms, model_version='Active Production Detector') for e in events]

@router.get('/export')
async def export_predictions(format: str=Query('csv', pattern='^(csv|json)$'), is_attack: Optional[bool]=None, limit: int=Query(5000, ge=1, le=25000), db: AsyncSession=Depends(get_db)):
    query = select(DetectionEventModel).order_by(desc(DetectionEventModel.timestamp)).limit(limit)
    if is_attack is not None:
        query = query.where(DetectionEventModel.is_attack == is_attack)
    res = await db.execute(query)
    records = res.scalars().all()
    timestamp_str = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    if format == 'json':
        data = [{'id': str(r.id), 'timestamp': r.timestamp.isoformat() if r.timestamp else None, 'source_ip': r.source_ip, 'destination_ip': r.destination_ip, 'source_port': r.source_port, 'destination_port': r.destination_port, 'protocol': r.protocol, 'packet_length': r.packet_length, 'flow_duration': r.flow_duration, 'is_attack': r.is_attack, 'prediction_label': r.prediction_label, 'attack_category': r.attack_category, 'confidence': r.confidence, 'inference_latency_ms': r.inference_latency_ms} for r in records]
        json_str = json.dumps(data, indent=2)
        return Response(content=json_str, media_type='application/json', headers={'Content-Disposition': f'attachment; filename="nids_detections_{timestamp_str}.json"'})
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Event ID', 'Timestamp', 'Source IP', 'Destination IP', 'Source Port', 'Destination Port', 'Protocol', 'Packet Length', 'Flow Duration', 'Is Attack', 'Prediction Label', 'Attack Category', 'Confidence', 'Latency (ms)'])
    for r in records:
        writer.writerow([str(r.id), r.timestamp.isoformat() if r.timestamp else '', r.source_ip, r.destination_ip, r.source_port, r.destination_port, r.protocol, r.packet_length, r.flow_duration, 'TRUE' if r.is_attack else 'FALSE', r.prediction_label, r.attack_category or '', round(r.confidence, 4), round(r.inference_latency_ms, 3)])
    csv_data = output.getvalue()
    return Response(content=csv_data, media_type='text/csv', headers={'Content-Disposition': f'attachment; filename="nids_detections_{timestamp_str}.csv"'})

@router.post('/stream/push', response_model=Dict[str, Any])
async def push_stream_flows(payload: StreamingPushRequest):
    engine = StreamingIntrusionEngine.get_instance()
    enqueued = await engine.enqueue_batch(payload.flows)
    for f in payload.flows:
        asyncio.create_task(big_data_facade.ingest_flow(f, enqueue_local=False, forward_kafka=True, write_raw_hdfs=True))
    return {'status': 'queued', 'enqueued_count': enqueued, 'queue_depth': engine.queue.qsize(), 'big_data_replicated': True}

@router.get('/stream/status', response_model=StreamingStatusResponse)
async def get_stream_status():
    engine = StreamingIntrusionEngine.get_instance()
    telemetry = engine.get_queue_telemetry()
    return StreamingStatusResponse(**telemetry)

@router.get('/stream/live')
async def live_stream_events():
    engine = StreamingIntrusionEngine.get_instance()
    sub_queue = engine.subscribe()

    async def event_generator():
        try:
            yield f"data: {json.dumps({'type': 'connected', 'timestamp': datetime.datetime.now().isoformat()})}\n\n"
            while True:
                event = await sub_queue.get()
                yield f'data: {json.dumps(event)}\n\n'
                sub_queue.task_done()
        except asyncio.CancelledError:
            engine.unsubscribe(sub_queue)
        finally:
            engine.unsubscribe(sub_queue)
    return StreamingResponse(event_generator(), media_type='text/event-stream', headers={'Cache-Control': 'no-cache', 'Connection': 'keep-alive', 'X-Accel-Buffering': 'no'})

@router.post('/simulator/start', response_model=SimulatorStatusResponse)
async def start_traffic_simulator(payload: SimulatorControlRequest):
    engine = StreamingIntrusionEngine.get_instance()
    status = engine.start_simulation(rate_per_second=payload.rate_per_second, attack_ratio=payload.attack_ratio, mode=payload.mode)
    return SimulatorStatusResponse(**status)

@router.post('/simulator/stop', response_model=SimulatorStatusResponse)
async def stop_traffic_simulator():
    engine = StreamingIntrusionEngine.get_instance()
    status = engine.stop_simulation()
    return SimulatorStatusResponse(**status)

@router.get('/simulator/status', response_model=SimulatorStatusResponse)
async def get_traffic_simulator_status():
    engine = StreamingIntrusionEngine.get_instance()
    status = engine.get_simulation_status()
    return SimulatorStatusResponse(**status)
