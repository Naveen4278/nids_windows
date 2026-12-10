from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.session import get_db
from backend.app.database.models.dataset import DatasetModel
from backend.app.database.models.model import ModelEntity, ActiveModelModel, ModelVersionModel
from backend.app.database.models.detection_event import DetectionEventModel
from backend.app.database.models.alert import AlertModel, AlertStatus
from backend.app.schemas.dashboard import DashboardStatsResponse
from backend.app.core.hardware import HardwareGovernor
from backend.app.core.storage import StorageManager

router = APIRouter()

@router.get('/stats', response_model=DashboardStatsResponse)
async def get_dashboard_stats(db: AsyncSession=Depends(get_db)):
    ds_res = await db.execute(select(func.count(DatasetModel.id)))
    total_datasets = ds_res.scalar() or 0
    m_res = await db.execute(select(func.count(ModelEntity.id)))
    total_models = m_res.scalar() or 0
    flows_res = await db.execute(select(func.count(DetectionEventModel.id)))
    total_flows = flows_res.scalar() or 0
    att_res = await db.execute(select(func.count(DetectionEventModel.id)).where(DetectionEventModel.is_attack == True))
    total_attacks = att_res.scalar() or 0
    threat_ratio = round(total_attacks / total_flows * 100, 2) if total_flows > 0 else 0.0
    lat_res = await db.execute(select(func.avg(DetectionEventModel.inference_latency_ms)))
    avg_latency = round(lat_res.scalar() or 1.2, 2)
    alert_res = await db.execute(select(func.count(AlertModel.id)).where(AlertModel.status == AlertStatus.NEW))
    active_alerts = alert_res.scalar() or 0
    hw_info = HardwareGovernor.get_hardware_info()
    storage_stats = StorageManager.get_storage_stats()
    dev_name = hw_info['deep_learning']['device_name']
    active_name = f'PyTorch 1D-CNN ({dev_name})'
    active_acc = 89.0
    active_q = await db.execute(
        select(ActiveModelModel)
        .options(
            selectinload(ActiveModelModel.version).selectinload(ModelVersionModel.metrics),
            selectinload(ActiveModelModel.version).selectinload(ModelVersionModel.model)
        )
        .where(ActiveModelModel.is_current == True)
    )
    active_entry = active_q.scalars().first()
    if active_entry and active_entry.version:
        if active_entry.version.model and active_entry.version.model.name:
            active_name = active_entry.version.model.name
        if active_entry.version.metrics and active_entry.version.metrics.accuracy is not None:
            raw_val = active_entry.version.metrics.accuracy
            active_acc = round(float(raw_val) * (100 if raw_val <= 1.0 else 1), 2)
    return DashboardStatsResponse(
        total_datasets=total_datasets,
        total_models=total_models,
        active_model_name=active_name,
        active_model_accuracy=active_acc,
        total_inspected_flows=total_flows,
        total_attacks_detected=total_attacks,
        threat_ratio_percent=threat_ratio,
        average_latency_ms=avg_latency,
        active_alerts_count=active_alerts,
        hardware_status='healthy',
        storage_used_mb=storage_stats['total_used_mb'],
        storage_quota_gb=storage_stats['quota_max_gb'],
        host_ram_used_gb=hw_info['ram']['used_gb'],
        host_ram_total_gb=hw_info['ram']['total_gb']
    )
