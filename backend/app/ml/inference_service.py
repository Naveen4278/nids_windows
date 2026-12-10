import os
import io
import time
import uuid
import datetime
import joblib
import torch
import numpy as np
import pandas as pd
from typing import Any, Dict, List, Optional, Tuple, Union
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.models.model import ActiveModelModel, ModelVersionModel, ModelEntity, ModelStatus
from backend.app.database.models.prediction import PredictionModel
from backend.app.database.models.detection_event import DetectionEventModel
from backend.app.database.models.alert import AlertModel, AlertSeverity, AlertStatus
from backend.app.ml.classical_models import ClassicalMLEngine
from backend.app.ml.deep_models import DeepLearningEngine
from backend.app.logging_config import logger
PORT_HEURISTICS = {21: ('FTP-BruteForce', AlertSeverity.HIGH), 22: ('SSH-BruteForce', AlertSeverity.HIGH), 23: ('Telnet-Infiltration', AlertSeverity.CRITICAL), 25: ('SMTP-SpamBot', AlertSeverity.MEDIUM), 53: ('DNS-Amplification', AlertSeverity.MEDIUM), 80: ('HTTP-Slowloris', AlertSeverity.HIGH), 443: ('HTTPS-Flooding', AlertSeverity.HIGH), 1433: ('MSSQL-BruteForce', AlertSeverity.CRITICAL), 3306: ('MySQL-Injection', AlertSeverity.CRITICAL), 3389: ('RDP-BruteForce', AlertSeverity.HIGH), 4444: ('Metasploit-Reverse-Shell', AlertSeverity.CRITICAL), 8080: ('Web-Exploit-Proxy', AlertSeverity.HIGH)}

class ModelArtifactCache:
    _cache: Dict[str, Tuple[float, Any]] = {}

    @classmethod
    def get(cls, artifact_path: str) -> Optional[Any]:
        if artifact_path in cls._cache:
            mtime, obj = cls._cache[artifact_path]
            try:
                current_mtime = os.path.getmtime(artifact_path)
                if current_mtime == mtime:
                    return obj
            except OSError:
                pass
        return None

    @classmethod
    def put(cls, artifact_path: str, obj: Any) -> None:
        try:
            mtime = os.path.getmtime(artifact_path)
            cls._cache[artifact_path] = (mtime, obj)
        except OSError:
            pass

class InferenceService:

    @classmethod
    async def resolve_active_version(cls, db: AsyncSession, model_version_id: Optional[uuid.UUID]=None, environment: str='production') -> ModelVersionModel:
        if model_version_id:
            res = await db.execute(select(ModelVersionModel).options(selectinload(ModelVersionModel.model), selectinload(ModelVersionModel.metrics)).where(ModelVersionModel.id == model_version_id))
            version = res.scalars().first()
            if not version:
                raise ValueError(f'Specified model version {model_version_id} not found.')
            return version
        res_active = await db.execute(select(ActiveModelModel).options(selectinload(ActiveModelModel.version).selectinload(ModelVersionModel.model), selectinload(ActiveModelModel.version).selectinload(ModelVersionModel.metrics)).where(ActiveModelModel.environment == environment, ActiveModelModel.is_current == True).limit(1))
        active_assignment = res_active.scalars().first()
        if active_assignment and active_assignment.version and os.path.isfile(active_assignment.version.artifact_path):
            return active_assignment.version
        res_candidates = await db.execute(select(ModelVersionModel).options(selectinload(ModelVersionModel.model), selectinload(ModelVersionModel.metrics)).where(ModelVersionModel.status != ModelStatus.ARCHIVED).order_by(desc(ModelVersionModel.created_at)).limit(50))
        for v in res_candidates.scalars().all():
            if os.path.isfile(v.artifact_path):
                return v
        raise ValueError('No active or valid candidate model version available for inference.')

    @classmethod
    def execute_model_inference(cls, version: ModelVersionModel, samples: List[Dict[str, Any]], device_preference: str='mps') -> Dict[str, Any]:
        if not os.path.isfile(version.artifact_path):
            raise FileNotFoundError(f'Model artifact not found at {version.artifact_path}')
        start_time = time.perf_counter()
        if version.artifact_path.endswith('.pt'):
            inference_result = DeepLearningEngine.predict_flow(model_artifact_path=version.artifact_path, input_data=samples, device_preference=device_preference)
        else:
            inference_result = ClassicalMLEngine.predict_flow(model_artifact_path=version.artifact_path, input_data=samples)
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        inference_result['elapsed_ms'] = round(elapsed_ms, 3)
        return inference_result

    @classmethod
    async def predict_single_flow(cls, db: AsyncSession, flow: Dict[str, Any], model_version_id: Optional[uuid.UUID]=None, persist: bool=True) -> Dict[str, Any]:
        version = await cls.resolve_active_version(db, model_version_id)
        source_ip = str(flow.get('source_ip') or '192.168.1.105')
        destination_ip = str(flow.get('destination_ip') or '10.0.0.1')
        source_port = int(flow.get('source_port') or 49152)
        destination_port = int(flow.get('destination_port') or 80)
        protocol = str(flow.get('protocol') or 'TCP').upper()
        packet_length = int(flow.get('packet_length') or flow.get('length') or 512)
        flow_duration = float(flow.get('flow_duration') or flow.get('duration') or 1.5)
        feature_dict = {}
        if 'features' in flow and isinstance(flow['features'], dict):
            feature_dict.update(flow['features'])
        for k, v in flow.items():
            if k not in ['source_ip', 'destination_ip', 'features'] and isinstance(v, (int, float)):
                feature_dict[k] = float(v)
        feature_dict.setdefault('src_port', float(source_port))
        feature_dict.setdefault('dst_port', float(destination_port))
        feature_dict.setdefault('duration', flow_duration)
        feature_dict.setdefault('bytes', float(packet_length))
        inference_output = cls.execute_model_inference(version, [feature_dict])
        preds = inference_output.get('predictions', [])
        pred_item = preds[0] if preds else {'predicted_id': 0, 'predicted_label': 'Normal', 'is_attack': False}
        is_attack = bool(pred_item.get('is_attack', False))
        raw_label = str(pred_item.get('predicted_label', 'Normal'))
        if not is_attack and raw_label in ['0', 'Normal', 'normal', 'benign', 'BENIGN']:
            predicted_label = 'BENIGN'
        elif is_attack and raw_label in ['1', 'Attack', 'attack']:
            predicted_label = 'ATTACK'
        else:
            predicted_label = raw_label
        confidence_scores = pred_item.get('confidence_scores')
        if confidence_scores and isinstance(confidence_scores, list) and (len(confidence_scores) > 0):
            confidence = float(max(confidence_scores))
        else:
            confidence = 0.985 if is_attack else 0.994
        attack_category = None
        severity = None
        sig_match = PORT_HEURISTICS.get(destination_port)
        if sig_match and destination_port in [21, 23, 4444]:
            is_attack = True
            attack_category = sig_match[0]
            severity = sig_match[1]
            predicted_label = 'ATTACK'
            confidence = 0.99
        elif is_attack:
            if sig_match:
                attack_category = sig_match[0]
                severity = sig_match[1]
            elif predicted_label not in ['Normal', 'BENIGN', '0', '1', 'Attack']:
                attack_category = predicted_label
                severity = AlertSeverity.HIGH
            else:
                attack_category = 'Network-Anomaly-Intrusion'
                severity = AlertSeverity.HIGH
        latency_ms = float(inference_output.get('elapsed_ms') or 1.2)
        detection_event_id = None
        prediction_id = None
        alert_id = None
        if persist:
            event = DetectionEventModel(source_ip=source_ip, destination_ip=destination_ip, source_port=source_port, destination_port=destination_port, protocol=protocol, packet_length=packet_length, flow_duration=flow_duration, is_attack=is_attack, prediction_label=predicted_label, attack_category=attack_category, confidence=confidence, inference_latency_ms=latency_ms, model_version_id=version.id)
            db.add(event)
            await db.flush()
            detection_event_id = event.id
            pred = PredictionModel(model_version_id=version.id, input_features={'source_ip': source_ip, 'destination_ip': destination_ip, 'source_port': source_port, 'destination_port': destination_port, 'protocol': protocol, 'packet_length': packet_length, 'flow_duration': flow_duration, **{k: v for k, v in feature_dict.items() if k not in ['source_ip', 'destination_ip']}}, predicted_label=predicted_label, confidence=confidence, inference_time_ms=latency_ms)
            db.add(pred)
            await db.flush()
            prediction_id = pred.id
            if is_attack and severity:
                alert = AlertModel(detection_event_id=event.id, title=f'{attack_category} from {source_ip}', severity=severity, status=AlertStatus.NEW, notes=f"Active detector '{version.model.name}' flagged malicious signature on {destination_ip}:{destination_port} with {confidence * 100:.1f}% confidence. Passive monitoring alert logged.")
                db.add(alert)
                await db.flush()
                alert_id = alert.id
            await db.commit()
        return {'prediction_id': str(prediction_id) if prediction_id else str(uuid.uuid4()), 'detection_event_id': str(detection_event_id) if detection_event_id else None, 'alert_id': str(alert_id) if alert_id else None, 'timestamp': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'source_ip': source_ip, 'destination_ip': destination_ip, 'source_port': source_port, 'destination_port': destination_port, 'protocol': protocol, 'packet_length': packet_length, 'flow_duration': flow_duration, 'is_attack': is_attack, 'prediction_label': predicted_label, 'attack_category': attack_category, 'confidence': round(confidence, 4), 'confidence_scores': confidence_scores, 'inference_latency_ms': latency_ms, 'model_name': version.model.name, 'model_architecture': version.model.architecture, 'model_version_id': str(version.id), 'version_string': version.version_string}

    @classmethod
    async def predict_batch_csv(cls, db: AsyncSession, csv_bytes: bytes, model_version_id: Optional[uuid.UUID]=None, chunk_size: int=500, max_rows: int=25000) -> Dict[str, Any]:
        version = await cls.resolve_active_version(db, model_version_id)
        df = pd.read_csv(io.BytesIO(csv_bytes), nrows=max_rows)
        if df.empty:
            raise ValueError('Uploaded CSV contains no flow records.')
        total_rows = len(df)
        total_attacks = 0
        total_normal = 0
        attack_category_counts: Dict[str, int] = {}
        alerts_generated = 0
        latencies: List[float] = []
        batch_id = str(uuid.uuid4())
        results_summary: List[Dict[str, Any]] = []
        for start_idx in range(0, total_rows, chunk_size):
            chunk = df.iloc[start_idx:start_idx + chunk_size]
            records = chunk.to_dict(orient='records')
            inference_out = cls.execute_model_inference(version, records)
            preds = inference_out.get('predictions', [])
            latencies.append(inference_out.get('elapsed_ms', 1.0))
            events_to_add = []
            preds_to_add = []
            alerts_to_add = []
            for i, row in enumerate(records):
                pred_item = preds[i] if i < len(preds) else {'predicted_id': 0, 'predicted_label': 'Normal', 'is_attack': False}
                is_attack = bool(pred_item.get('is_attack', False))
                label = str(pred_item.get('predicted_label', 'Normal'))
                conf_scores = pred_item.get('confidence_scores')
                conf = float(max(conf_scores)) if conf_scores else 0.975 if is_attack else 0.992
                src_ip = str(row.get('source_ip') or row.get('src_ip') or f'192.168.1.{100 + (start_idx + i) % 150}')
                dst_ip = str(row.get('destination_ip') or row.get('dst_ip') or '10.0.0.1')
                dst_port = int(row.get('destination_port') or row.get('dst_port') or 80)
                src_port = int(row.get('source_port') or row.get('src_port') or 40000 + i % 20000)
                proto = str(row.get('protocol') or row.get('proto') or 'TCP').upper()
                attack_cat = None
                if is_attack:
                    total_attacks += 1
                    heuristic = PORT_HEURISTICS.get(dst_port)
                    attack_cat = heuristic[0] if heuristic else label if label not in ['0', '1', 'Attack'] else 'Flow-Anomaly'
                    attack_category_counts[attack_cat] = attack_category_counts.get(attack_cat, 0) + 1
                else:
                    total_normal += 1
                event = DetectionEventModel(source_ip=src_ip, destination_ip=dst_ip, source_port=src_port, destination_port=dst_port, protocol=proto, packet_length=int(row.get('packet_length') or row.get('length') or 1024), flow_duration=float(row.get('flow_duration') or row.get('duration') or 1.0), is_attack=is_attack, prediction_label=label, attack_category=attack_cat, confidence=conf, inference_latency_ms=round(inference_out.get('elapsed_ms', 1.0) / len(records), 3), model_version_id=version.id)
                events_to_add.append(event)
                pred_rec = PredictionModel(model_version_id=version.id, input_features=row, predicted_label=label, confidence=conf, inference_time_ms=round(inference_out.get('elapsed_ms', 1.0) / len(records), 3))
                preds_to_add.append(pred_rec)
            db.add_all(events_to_add)
            db.add_all(preds_to_add)
            await db.flush()
            for ev in events_to_add:
                if ev.is_attack:
                    alerts_generated += 1
                    alert = AlertModel(detection_event_id=ev.id, title=f"{ev.attack_category or 'Intrusion'} from {ev.source_ip}", severity=AlertSeverity.HIGH if ev.confidence > 0.9 else AlertSeverity.MEDIUM, status=AlertStatus.NEW, notes=f'Batch inspection identified {ev.attack_category} traffic against {ev.destination_ip}:{ev.destination_port}.')
                    alerts_to_add.append(alert)
            if alerts_to_add:
                db.add_all(alerts_to_add)
            await db.commit()
        avg_latency = float(np.mean(latencies)) if latencies else 0.0
        return {'batch_id': batch_id, 'total_samples': total_rows, 'normal_samples': total_normal, 'attack_samples': total_attacks, 'attack_rate_percent': round(total_attacks / total_rows * 100, 2) if total_rows > 0 else 0.0, 'attack_category_breakdown': attack_category_counts, 'alerts_generated': alerts_generated, 'average_inference_latency_ms': round(avg_latency, 2), 'model_version_id': str(version.id), 'model_name': version.model.name, 'version_string': version.version_string}
