import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.session import get_db
from backend.app.database.models.prediction import PredictionModel
from backend.app.ml.explainability import ExplainabilityEngine
from backend.app.schemas.explainability import GlobalImportanceRequest, GlobalImportanceResponse, LocalExplanationRequest, LocalExplanationResponse, ExplanationHistoryItem
router = APIRouter()

@router.post('/global', response_model=GlobalImportanceResponse)
async def get_global_importance(payload: GlobalImportanceRequest=GlobalImportanceRequest(), db: AsyncSession=Depends(get_db)):
    try:
        res = await ExplainabilityEngine.compute_global_importance(db=db, model_version_id=payload.model_version_id, max_background_samples=payload.max_background_samples, persist=True)
        return res
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to compute global SHAP importance: {str(e)}')

@router.post('/local', response_model=LocalExplanationResponse)
async def get_local_explanation(payload: LocalExplanationRequest, db: AsyncSession=Depends(get_db)):
    try:
        res = await ExplainabilityEngine.compute_local_explanation(db=db, flow_input=payload.flow_input, model_version_id=payload.model_version_id, prediction_id=payload.prediction_id, persist=True)
        return res
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to compute local SHAP explanation: {str(e)}')

@router.get('/prediction/{prediction_id}', response_model=LocalExplanationResponse)
async def get_prediction_explanation(prediction_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    pred = await db.get(PredictionModel, prediction_id)
    if not pred:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Prediction record {prediction_id} not found')
    flow_data = pred.raw_features or {}
    try:
        res = await ExplainabilityEngine.compute_local_explanation(db=db, flow_input=flow_data, model_version_id=pred.model_version_id, prediction_id=pred.id, persist=True)
        return res
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to explain prediction: {str(e)}')

@router.get('/history', response_model=List[ExplanationHistoryItem])
async def list_explanation_history(limit: int=Query(default=20, ge=1, le=100), db: AsyncSession=Depends(get_db)):
    try:
        history = await ExplainabilityEngine.get_explanation_history(db=db, limit=limit)
        return history
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to fetch explanation history: {str(e)}')
