import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.session import get_db
from backend.app.database.models.alert import AlertModel, AlertSeverity, AlertStatus
from backend.app.schemas.alert import AlertResponse, AlertUpdate
router = APIRouter()

@router.get('', response_model=List[AlertResponse])
async def list_alerts(severity: Optional[AlertSeverity]=None, status_filter: Optional[AlertStatus]=None, db: AsyncSession=Depends(get_db)):
    query = select(AlertModel)
    if severity:
        query = query.where(AlertModel.severity == severity)
    if status_filter:
        query = query.where(AlertModel.status == status_filter)
    result = await db.execute(query.order_by(AlertModel.created_at.desc()).limit(100))
    return result.scalars().all()

@router.patch('/{alert_id}', response_model=AlertResponse)
async def update_alert(alert_id: uuid.UUID, payload: AlertUpdate, db: AsyncSession=Depends(get_db)):
    alert = await db.get(AlertModel, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail='Alert not found')
    if payload.status:
        alert.status = payload.status
    if payload.notes is not None:
        alert.notes = payload.notes
    if payload.assigned_to:
        alert.assigned_to = payload.assigned_to
    await db.commit()
    await db.refresh(alert)
    return alert
