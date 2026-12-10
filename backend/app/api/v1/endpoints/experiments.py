import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.session import get_db
from backend.app.database.models.experiment import ExperimentModel
from backend.app.schemas.experiment import ExperimentCreate, ExperimentResponse
router = APIRouter()

@router.get('', response_model=List[ExperimentResponse])
async def list_experiments(db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(ExperimentModel).order_by(ExperimentModel.created_at.desc()))
    return result.scalars().all()

@router.post('', response_model=ExperimentResponse, status_code=status.HTTP_201_CREATED)
async def create_experiment(payload: ExperimentCreate, db: AsyncSession=Depends(get_db)):
    exp = ExperimentModel(name=payload.name, description=payload.description, dataset_id=payload.dataset_id, notes=payload.notes, status='active')
    db.add(exp)
    await db.commit()
    await db.refresh(exp)
    return exp

@router.get('/{experiment_id}', response_model=ExperimentResponse)
async def get_experiment(experiment_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    exp = await db.get(ExperimentModel, experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail='Experiment not found')
    return exp
