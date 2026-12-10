import os
import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.session import get_db
from backend.app.database.models.report import ReportModel, ReportFormat
from backend.app.schemas.report import ReportGenerateRequest, ReportResponse
from backend.app.core.storage import StorageManager
from backend.app.services.report_generator import ReportGenerator
router = APIRouter()

@router.get('', response_model=List[ReportResponse])
async def list_reports(db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(ReportModel).order_by(ReportModel.created_at.desc()))
    return result.scalars().all()

@router.post('/generate', response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def generate_report(payload: ReportGenerateRequest, db: AsyncSession=Depends(get_db)):
    try:
        rep = await ReportGenerator.create_and_save_report(db=db, title=payload.title, category=payload.category, report_format=payload.format, parameters=payload.parameters or {})
        return rep
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to generate report: {str(e)}')

@router.get('/{report_id}/download')
async def download_report(report_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    rep = await db.get(ReportModel, report_id)
    if not rep:
        raise HTTPException(status_code=404, detail='Report record not found')
    filename = os.path.basename(rep.file_path)
    safe_path = StorageManager.resolve_safe_path('reports', filename)
    if not safe_path.exists():
        raise HTTPException(status_code=404, detail='Report file not found on storage')
    media_type = 'application/pdf'
    if rep.format == ReportFormat.CSV:
        media_type = 'text/csv'
    elif rep.format == ReportFormat.JSON:
        media_type = 'application/json'
    return FileResponse(path=str(safe_path), filename=filename, media_type=media_type)
