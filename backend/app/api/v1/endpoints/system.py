import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.session import get_db
from backend.app.database.models.system_log import SystemLogModel, SystemLogLevel
from backend.app.database.models.user import UserModel, UserRole
from backend.app.schemas.system_log import SystemLogCreate, SystemLogResponse
from backend.app.schemas.system import SystemSettingsResponse, SystemSettingsUpdate
from backend.app.core.security import get_current_user
from backend.app.config import settings
router = APIRouter()

@router.get('/settings', response_model=SystemSettingsResponse)
async def get_system_settings(db: AsyncSession=Depends(get_db)):
    db_connected = True
    try:
        await db.execute(select(1))
    except Exception:
        db_connected = False
    return SystemSettingsResponse(ram_limit_percent=float(settings.MAX_RAM_PERCENT), storage_quota_gb=float(settings.MAX_STORAGE_GB), min_free_disk_gb=float(settings.MIN_FREE_DISK_GB), accelerator_device=str(settings.ACCELERATOR_DEVICE), mps_cache_clearance=str(settings.MPS_CACHE_CLEARANCE), confidence_threshold=float(settings.CONFIDENCE_THRESHOLD), retention_days=int(settings.RETENTION_DAYS), database_url='postgresql+asyncpg://rajasurendra@localhost:5432/nids_db', database_connected=db_connected, environment=settings.ENV, version=settings.APP_VERSION)

@router.post('/settings', response_model=SystemSettingsResponse)
async def update_system_settings(payload: SystemSettingsUpdate, db: AsyncSession=Depends(get_db), current_user: Optional[UserModel]=Depends(get_current_user)):
    if current_user and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Access denied. Administrator privileges required to alter host governance settings.')
    if payload.ram_limit_percent is not None:
        settings.MAX_RAM_PERCENT = payload.ram_limit_percent
    if payload.storage_quota_gb is not None:
        settings.MAX_STORAGE_GB = payload.storage_quota_gb
    if payload.min_free_disk_gb is not None:
        settings.MIN_FREE_DISK_GB = payload.min_free_disk_gb
    if payload.accelerator_device is not None:
        settings.ACCELERATOR_DEVICE = payload.accelerator_device
    if payload.mps_cache_clearance is not None:
        settings.MPS_CACHE_CLEARANCE = payload.mps_cache_clearance
    if payload.confidence_threshold is not None:
        settings.CONFIDENCE_THRESHOLD = payload.confidence_threshold
    if payload.retention_days is not None:
        settings.RETENTION_DAYS = payload.retention_days
    log = SystemLogModel(level=SystemLogLevel.INFO, component='system_governance', message='System resource governor and detection thresholds updated via console.', user_id=current_user.id if current_user else None, context={'ram_limit_percent': settings.MAX_RAM_PERCENT, 'storage_quota_gb': settings.MAX_STORAGE_GB, 'min_free_disk_gb': settings.MIN_FREE_DISK_GB, 'accelerator_device': settings.ACCELERATOR_DEVICE, 'mps_cache_clearance': settings.MPS_CACHE_CLEARANCE, 'confidence_threshold': settings.CONFIDENCE_THRESHOLD, 'retention_days': settings.RETENTION_DAYS})
    db.add(log)
    await db.commit()
    return SystemSettingsResponse(ram_limit_percent=float(settings.MAX_RAM_PERCENT), storage_quota_gb=float(settings.MAX_STORAGE_GB), min_free_disk_gb=float(settings.MIN_FREE_DISK_GB), accelerator_device=str(settings.ACCELERATOR_DEVICE), mps_cache_clearance=str(settings.MPS_CACHE_CLEARANCE), confidence_threshold=float(settings.CONFIDENCE_THRESHOLD), retention_days=int(settings.RETENTION_DAYS), database_url='postgresql+asyncpg://rajasurendra@localhost:5432/nids_db', database_connected=True, environment=settings.ENV, version=settings.APP_VERSION)

@router.get('/logs', response_model=List[SystemLogResponse])
async def list_system_logs(level: Optional[SystemLogLevel]=None, limit: int=Query(50, ge=1, le=200), db: AsyncSession=Depends(get_db)):
    query = select(SystemLogModel)
    if level:
        query = query.where(SystemLogModel.level == level)
    result = await db.execute(query.order_by(SystemLogModel.timestamp.desc()).limit(limit))
    return result.scalars().all()

@router.post('/logs', response_model=SystemLogResponse, status_code=status.HTTP_201_CREATED)
async def create_system_log(payload: SystemLogCreate, db: AsyncSession=Depends(get_db)):
    log = SystemLogModel(level=payload.level, component=payload.component, message=payload.message, context=payload.context)
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return log
