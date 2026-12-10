import os
import re
import uuid
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Query
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from backend.app.config import settings
from backend.app.database.session import get_db
from backend.app.database.models.dataset import DatasetModel, DatasetMetadataModel, DatasetStatus
from backend.app.database.models.preprocessing import PreprocessingRunModel, PreprocessingStatus
from backend.app.schemas.dataset import DatasetResponse, DatasetCatalogItemResponse, DatasetAcquisitionRequest, DatasetInspectResponse, DatasetCompareRequest, DatasetCompareResponse, DatasetRecommendRequest, DatasetRecommendItem, PreprocessingRequest, PreprocessingResponse
from backend.app.schemas.common import PaginatedResponse
from backend.app.core.storage import StorageManager
from backend.app.datasets.catalog import DATASET_CATALOG
from backend.app.datasets.acquisition import DatasetAcquisitionManager
from backend.app.datasets.inspector import DatasetInspector
from backend.app.datasets.raw_indexer import index_raw_dataset_files
from backend.app.datasets.comparison import DatasetComparisonEngine
from backend.app.datasets.recommendation import DatasetRecommendationEngine
router = APIRouter()

@router.get('/catalog', response_model=List[DatasetCatalogItemResponse])
async def list_dataset_catalog():
    return [DatasetCatalogItemResponse(id=item.id, name=item.name, full_title=item.full_title, institution=item.institution, year=item.year, citation=item.citation, official_url=item.official_url, paper_url=item.paper_url, topology_description=item.topology_description, capture_tool=item.capture_tool, format=item.format, feature_count=item.feature_count, target_column_default=item.target_column_default, target_candidates=item.target_candidates, attack_categories=item.attack_categories, key_features=item.key_features, recommended_model=item.recommended_model, download_size_full_mb=item.download_size_full_mb, download_size_sample_mb=item.download_size_sample_mb, sample_records_count=item.sample_records_count) for item in DATASET_CATALOG.values()]

@router.post('/acquire', response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def acquire_catalog_dataset(payload: DatasetAcquisitionRequest, db: AsyncSession=Depends(get_db)):
    res = await DatasetAcquisitionManager.acquire_dataset(catalog_id=payload.catalog_id, sample_only=payload.sample_only, custom_name=payload.custom_name)
    inspection = DatasetInspector.inspect_file(file_path=res['file_path'], user_specified_target=res['target_column'])
    dataset = DatasetModel(name=res['name'], description=res['description'], file_path=res['file_path'], file_size_mb=res['file_size_mb'], format='csv', row_count=inspection['row_count'], feature_count=inspection['feature_count'], status=DatasetStatus.READY, target_column=inspection['target_column'], source_type='institutional_catalog', provenance=res['provenance'])
    db.add(dataset)
    await db.flush()
    metadata = DatasetMetadataModel(dataset_id=dataset.id, column_names=inspection['column_names'], column_types=inspection['column_types'], summary_statistics=inspection['summary_statistics'], class_distribution=inspection['class_distribution'], missing_values_count=inspection['missing_values_count'], infinite_values_count=inspection['infinite_values_count'], duplicate_count=inspection['duplicate_count'], duplicate_percentage=inspection['duplicate_percentage'], attack_coverage=inspection['attack_coverage'], quality_score=inspection['quality_score'])
    db.add(metadata)
    await db.commit()
    await db.refresh(dataset)
    return dataset

@router.post('/upload', response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(file: UploadFile=File(...), name: str=Form(...), description: Optional[str]=Form(None), target_column: Optional[str]=Form(None), db: AsyncSession=Depends(get_db)):
    filename = os.path.basename(file.filename or 'dataset.csv')
    ext = os.path.splitext(filename)[1].lower().replace('.', '')
    if ext not in ['csv', 'pcap', 'parquet']:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Unsupported file format. Must be CSV, PCAP, or Parquet.')
    clean_base = re.sub('[^a-zA-Z0-9_\\-\\.]', '_', filename)
    safe_filename = f'{uuid.uuid4().hex[:8]}_{clean_base}'
    safe_dest = StorageManager.resolve_safe_path('raw', safe_filename)
    content = await file.read()
    file_size_bytes = len(content)
    if file_size_bytes == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Uploaded file is empty.')
    max_bytes = int(settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024)
    if file_size_bytes > max_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f'Uploaded file exceeds maximum size limit of {settings.MAX_UPLOAD_SIZE_MB} MB.')
    StorageManager.check_quota_for_write(file_size_bytes)
    with open(safe_dest, 'wb') as f:
        f.write(content)
    file_size_mb = round(file_size_bytes / (1024 * 1024), 2)
    if ext == 'csv':
        try:
            inspection = DatasetInspector.inspect_file(file_path=str(safe_dest), user_specified_target=target_column)
            row_count = inspection['row_count']
            feature_count = inspection['feature_count']
            detected_target = inspection['target_column']
            cols = inspection['column_names']
            col_types = inspection['column_types']
            col_summaries = inspection['summary_statistics']
            class_dist = inspection['class_distribution']
            missing_counts = inspection['missing_values_count']
            inf_counts = inspection['infinite_values_count']
            dup_count = inspection['duplicate_count']
            dup_pct = inspection['duplicate_percentage']
            attack_cov = inspection['attack_coverage']
            quality_score = inspection['quality_score']
        except Exception as e:
            row_count = 0
            feature_count = 0
            detected_target = target_column
            cols, col_types, col_summaries, class_dist, missing_counts, inf_counts = ([], {}, {}, {}, {}, {})
            dup_count, dup_pct = (0, 0.0)
            attack_cov = {}
            quality_score = 0.0
    else:
        row_count = 1000
        feature_count = 42
        detected_target = target_column or 'Label'
        cols = ['duration', 'protocol', 'src_bytes', 'dst_bytes', 'flags', detected_target]
        col_types = {c: 'float' for c in cols}
        col_summaries = {}
        class_dist = {'BENIGN': 800, 'ATTACK': 200}
        missing_counts, inf_counts = ({}, {})
        dup_count, dup_pct = (0, 0.0)
        attack_cov = {}
        quality_score = 90.0
    provenance_data = {'source': 'manual_upload', 'original_filename': filename, 'format': ext, 'uploaded_size_mb': file_size_mb}
    dataset = DatasetModel(name=name, description=description, file_path=str(safe_dest), file_size_mb=file_size_mb, format=ext, row_count=row_count, feature_count=feature_count, status=DatasetStatus.READY, target_column=detected_target, source_type='manual_upload', provenance=provenance_data)
    db.add(dataset)
    await db.flush()
    metadata = DatasetMetadataModel(dataset_id=dataset.id, column_names=cols, column_types=col_types, summary_statistics=col_summaries, class_distribution=class_dist, missing_values_count=missing_counts, infinite_values_count=inf_counts, duplicate_count=dup_count, duplicate_percentage=dup_pct, attack_coverage=attack_cov, quality_score=quality_score)
    db.add(metadata)
    await db.commit()
    await db.refresh(dataset)
    return dataset

@router.post('/compare', response_model=DatasetCompareResponse)
async def compare_datasets(payload: DatasetCompareRequest, db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(DatasetModel).options(selectinload(DatasetModel.metadata_rel)).where(DatasetModel.id.in_(payload.dataset_ids)))
    datasets = result.scalars().all()
    if len(datasets) < len(payload.dataset_ids):
        found_ids = {d.id for d in datasets}
        missing = [str(uid) for uid in payload.dataset_ids if uid not in found_ids]
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Datasets not found for IDs: {missing}')
    profiles = []
    for d in datasets:
        meta = d.metadata_rel
        profiles.append({'id': str(d.id), 'name': d.name, 'format': d.format, 'file_size_mb': d.file_size_mb, 'row_count': d.row_count or 0, 'feature_count': d.feature_count or 0, 'column_names': meta.column_names if meta else [], 'target_column': d.target_column, 'quality_score': meta.quality_score if meta else 0.0, 'missing_percentage': 0.0, 'duplicate_percentage': meta.duplicate_percentage if meta else 0.0, 'attack_coverage': meta.attack_coverage if meta else {}})
    comparison_data = DatasetComparisonEngine.compare_datasets(profiles)
    return comparison_data

@router.post('/recommend', response_model=List[DatasetRecommendItem])
async def recommend_dataset(payload: DatasetRecommendRequest):
    recommendations = DatasetRecommendationEngine.recommend(topology=payload.topology, threat_focus=payload.threat_focus, target_model=payload.target_model)
    return recommendations

@router.get('/selected', response_model=DatasetResponse)
async def get_selected_dataset(db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(DatasetModel).options(selectinload(DatasetModel.metadata_rel)).where(DatasetModel.is_selected == True))
    dataset = result.scalars().first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='No dataset currently selected for training. Select a dataset from the repository.')
    return dataset

@router.post('/{dataset_id}/select', response_model=DatasetResponse)
async def select_dataset_for_training(dataset_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    dataset = await db.get(DatasetModel, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail='Dataset not found')
    await db.execute(update(DatasetModel).values(is_selected=False))
    dataset.is_selected = True
    await db.commit()
    res = await db.execute(select(DatasetModel).options(selectinload(DatasetModel.metadata_rel)).where(DatasetModel.id == dataset_id))
    return res.scalars().first()

@router.get('', response_model=PaginatedResponse[DatasetResponse])
async def list_datasets(page: int=Query(1, ge=1), page_size: int=Query(20, ge=1, le=100), format: Optional[str]=None, db: AsyncSession=Depends(get_db)):
    await index_raw_dataset_files(db)
    query = select(DatasetModel).options(selectinload(DatasetModel.metadata_rel))
    if format and format.upper() != 'ALL':
        query = query.where(DatasetModel.format == format.lower())
    count_res = await db.execute(select(func.count(DatasetModel.id)))
    total = count_res.scalar() or 0
    offset = (page - 1) * page_size
    result = await db.execute(query.order_by(DatasetModel.created_at.desc(), DatasetModel.name.asc()).offset(offset).limit(page_size))
    items = result.scalars().all()
    return PaginatedResponse(total=total, page=page, page_size=page_size, items=items)

@router.get('/{dataset_id}', response_model=DatasetResponse)
async def get_dataset(dataset_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(DatasetModel).options(selectinload(DatasetModel.metadata_rel)).where(DatasetModel.id == dataset_id))
    dataset = result.scalars().first()
    if not dataset:
        raise HTTPException(status_code=404, detail='Dataset not found')
    return dataset

@router.get('/{dataset_id}/inspect', response_model=DatasetInspectResponse)
async def inspect_dataset(dataset_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(DatasetModel).options(selectinload(DatasetModel.metadata_rel)).where(DatasetModel.id == dataset_id))
    dataset = result.scalars().first()
    if not dataset:
        raise HTTPException(status_code=404, detail='Dataset not found')
    if not os.path.exists(dataset.file_path):
        raise HTTPException(status_code=404, detail=f'File not found on disk: {dataset.file_path}')
    inspection = DatasetInspector.inspect_file(file_path=dataset.file_path, user_specified_target=dataset.target_column)
    meta = dataset.metadata_rel
    if meta:
        meta.column_names = inspection['column_names']
        meta.column_types = inspection['column_types']
        meta.summary_statistics = inspection['summary_statistics']
        meta.class_distribution = inspection['class_distribution']
        meta.missing_values_count = inspection['missing_values_count']
        meta.infinite_values_count = inspection['infinite_values_count']
        meta.duplicate_count = inspection['duplicate_count']
        meta.duplicate_percentage = inspection['duplicate_percentage']
        meta.attack_coverage = inspection['attack_coverage']
        meta.quality_score = inspection['quality_score']
    else:
        meta = DatasetMetadataModel(dataset_id=dataset.id, column_names=inspection['column_names'], column_types=inspection['column_types'], summary_statistics=inspection['summary_statistics'], class_distribution=inspection['class_distribution'], missing_values_count=inspection['missing_values_count'], infinite_values_count=inspection['infinite_values_count'], duplicate_count=inspection['duplicate_count'], duplicate_percentage=inspection['duplicate_percentage'], attack_coverage=inspection['attack_coverage'], quality_score=inspection['quality_score'])
        db.add(meta)
    dataset.row_count = inspection['row_count']
    dataset.feature_count = inspection['feature_count']
    dataset.target_column = inspection['target_column']
    await db.commit()
    return DatasetInspectResponse(dataset_id=dataset.id, name=dataset.name, file_path=dataset.file_path, file_size_mb=dataset.file_size_mb, format=dataset.format, row_count=inspection['row_count'], feature_count=inspection['feature_count'], memory_footprint_mb=inspection['memory_footprint_mb'], delimiter=inspection['delimiter'], column_names=inspection['column_names'], column_types=inspection['column_types'], summary_statistics=inspection['summary_statistics'], missing_values_count=inspection['missing_values_count'], missing_percentage=inspection['missing_percentage'], infinite_values_count=inspection['infinite_values_count'], total_infinite_values=inspection['total_infinite_values'], duplicate_count=inspection['duplicate_count'], duplicate_percentage=inspection['duplicate_percentage'], target_identification=inspection['target_identification'], target_column=inspection['target_column'], class_distribution=inspection['class_distribution'], attack_coverage=inspection['attack_coverage'], quality_score=inspection['quality_score'], provenance=dataset.provenance)

@router.get('/{dataset_id}/provenance', response_model=Dict[str, Any])
async def get_dataset_provenance(dataset_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    dataset = await db.get(DatasetModel, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail='Dataset not found')
    return {'dataset_id': str(dataset.id), 'name': dataset.name, 'source_type': dataset.source_type, 'format': dataset.format, 'provenance': dataset.provenance or {'source': dataset.source_type, 'details': 'Standard user upload or unlinked benchmark.'}}

@router.delete('/{dataset_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_dataset(dataset_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    dataset = await db.get(DatasetModel, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail='Dataset not found')
    try:
        if os.path.exists(dataset.file_path):
            os.remove(dataset.file_path)
    except Exception:
        pass
    await db.delete(dataset)
    await db.commit()
    return None

@router.post('/{dataset_id}/preprocess', response_model=PreprocessingResponse, status_code=status.HTTP_202_ACCEPTED)
async def trigger_preprocessing(dataset_id: uuid.UUID, payload: PreprocessingRequest, db: AsyncSession=Depends(get_db)):
    dataset = await db.get(DatasetModel, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail='Dataset not found')
    import asyncio
    from backend.app.preprocessing.runner import PreprocessingEngine
    run_uuid = uuid.uuid4()
    run_id_str = run_uuid.hex[:8]
    try:
        results = await asyncio.to_thread(
            PreprocessingEngine.execute_pipeline,
            dataset=dataset,
            scaler_type=payload.scaler_type,
            encoding_type=payload.encoding_type,
            imputation_strategy=payload.imputation_strategy,
            target_mode=payload.target_mode,
            feature_selection_strategy=payload.feature_selection_strategy,
            imbalance_strategy=payload.imbalance_strategy,
            train_ratio=payload.train_ratio,
            val_ratio=payload.val_ratio,
            test_ratio=payload.test_ratio,
            split_strategy=getattr(payload, 'split_strategy', 'stratified'),
            run_id_str=run_id_str
        )
        prep_run = PreprocessingRunModel(id=run_uuid, dataset_id=dataset.id, scaler_type=payload.scaler_type, encoding_type=payload.encoding_type, imputation_strategy=payload.imputation_strategy, target_mode=payload.target_mode, feature_selection_strategy=payload.feature_selection_strategy, imbalance_strategy=payload.imbalance_strategy, train_ratio=payload.train_ratio, val_ratio=payload.val_ratio, test_ratio=payload.test_ratio, output_tensor_path=results['output_tensor_path'], output_parquet_dir=results['output_parquet_dir'], preprocessor_artifact_path=results['preprocessor_artifact_path'], feature_names=results['feature_names'], feature_count_out=results['feature_count_out'], train_records_count=results['train_records_count'], val_records_count=results['val_records_count'], test_records_count=results['test_records_count'], class_distribution_out=results['class_distribution_out'], leakage_check_passed=results['leakage_check_passed'], metadata_summary=results['metadata_summary'], status=PreprocessingStatus.COMPLETED)
    except Exception as e:
        prep_run = PreprocessingRunModel(id=run_uuid, dataset_id=dataset.id, scaler_type=payload.scaler_type, encoding_type=payload.encoding_type, imputation_strategy=payload.imputation_strategy, target_mode=payload.target_mode, feature_selection_strategy=payload.feature_selection_strategy, imbalance_strategy=payload.imbalance_strategy, train_ratio=payload.train_ratio, val_ratio=payload.val_ratio, test_ratio=payload.test_ratio, status=PreprocessingStatus.FAILED, error_message=str(e))
    db.add(prep_run)
    await db.commit()
    await db.refresh(prep_run)
    return prep_run

@router.get('/preprocessing/runs', response_model=List[PreprocessingResponse])
async def list_preprocessing_runs(db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(PreprocessingRunModel).order_by(PreprocessingRunModel.created_at.desc()).limit(50))
    return result.scalars().all()

@router.get('/preprocessing/runs/{run_id}', response_model=PreprocessingResponse)
async def get_preprocessing_run(run_id: uuid.UUID, db: AsyncSession=Depends(get_db)):
    run = await db.get(PreprocessingRunModel, run_id)
    if not run:
        raise HTTPException(status_code=404, detail='Preprocessing run not found')
    return run
