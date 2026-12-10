import os
import pytest
import uuid
from httpx import AsyncClient
from sqlalchemy import select
from backend.app.database.session import AsyncSessionLocal
from backend.app.database.models import ModelCategory, ModelEntity, ModelVersionModel, ModelStatus, ActiveModelModel, ModelMetricModel, DatasetModel, ModelExplanationHistoryModel, ReportModel

@pytest.fixture
async def setup_test_model():
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(ActiveModelModel))
        active = res.scalars().first()
        if active:
            version = await session.get(ModelVersionModel, active.model_version_id)
            if version:
                return version
        ds = DatasetModel(name='Test-UNSW-NB15', file_path='data/datasets/test.parquet', format='parquet', file_size_mb=1.5, row_count=5000, feature_count=20, target_column='label')
        session.add(ds)
        await session.flush()
        model = ModelEntity(name='RandomForest_Test', architecture='RandomForest', category=ModelCategory.MACHINE_LEARNING, framework='scikit-learn')
        session.add(model)
        await session.flush()
        version = ModelVersionModel(model_id=model.id, version_string='v1.0.0-test', artifact_path='data/models/randomforest-flowdefense-v1_v1.0.0.joblib', status=ModelStatus.ACTIVE, file_size_mb=5.4)
        session.add(version)
        await session.flush()
        metric = ModelMetricModel(model_version_id=version.id, test_dataset_id=ds.id, accuracy=0.9635, precision=0.958, recall=0.952, f1_score=0.955, auc_roc=0.988, latency_ms=1.9, confusion_matrix=[[1900, 50], [45, 1505]], per_class_metrics={'best_val_accuracy': 0.961, 'best_cv_score': 0.955, 'val_macro_f1': 0.9515, 'val_precision': 0.954, 'val_recall': 0.949})
        session.add(metric)
        active_rec = ActiveModelModel(model_version_id=version.id)
        session.add(active_rec)
        await session.commit()
        await session.refresh(version)
        return version

@pytest.mark.asyncio
async def test_global_shap_feature_importance(async_client: AsyncClient, setup_test_model):
    res = await async_client.post('/api/v1/explainability/global', json={'max_background_samples': 25})
    assert res.status_code == 200, res.text
    data = res.json()
    assert 'model_name' in data
    assert 'global_feature_importance' in data
    features = data['global_feature_importance']
    assert len(features) > 0
    for i, f in enumerate(features):
        assert f['rank'] == i + 1
        assert 'feature_name' in f
        assert 'importance_score' in f
        assert 'mean_abs_shap' in f
    total_score = sum((f['importance_score'] for f in features))
    assert 0.95 <= total_score <= 1.05
    async with AsyncSessionLocal() as session:
        hist_res = await session.execute(select(ModelExplanationHistoryModel).where(ModelExplanationHistoryModel.explanation_type == 'global'))
        history = hist_res.scalars().all()
        assert len(history) > 0

@pytest.mark.asyncio
async def test_local_shap_explanation(async_client: AsyncClient, setup_test_model):
    sample_flow = {'destination_port': 4444, 'source_port': 51234, 'flow_duration': 0.05, 'packet_length': 1400, 'byte_rate': 85000.0}
    res = await async_client.post('/api/v1/explainability/local', json={'flow_input': sample_flow})
    assert res.status_code == 200, res.text
    data = res.json()
    assert 'base_value' in data
    assert 'output_value' in data
    assert 'predicted_probability' in data
    assert 'top_features_pushing_attack' in data
    assert 'top_features_pushing_normal' in data
    assert 'all_contributions' in data
    for c in data['all_contributions']:
        assert c['direction'] in ['attack', 'normal']
        assert c['absolute_impact'] >= 0.0

@pytest.mark.asyncio
async def test_explanation_history_endpoint(async_client: AsyncClient, setup_test_model):
    await async_client.post('/api/v1/explainability/global', json={'max_background_samples': 20})
    res = await async_client.get('/api/v1/explainability/history?limit=10')
    assert res.status_code == 200, res.text
    history = res.json()
    assert isinstance(history, list)
    assert len(history) > 0
    item = history[0]
    assert 'explanation_type' in item
    assert 'baseline_value' in item
    assert 'output_value' in item

@pytest.mark.asyncio
async def test_pdf_report_generation(async_client: AsyncClient, setup_test_model):
    payload = {'title': 'Quarterly NIDS Verification Audit', 'category': 'model_audit', 'format': 'pdf', 'parameters': {'scope': 'Production Inspection', 'retention_days': 90}}
    res = await async_client.post('/api/v1/reports/generate', json=payload)
    assert res.status_code == 201, res.text
    data = res.json()
    assert data['format'] == 'pdf'
    assert data['status'] == 'ready'
    assert data['file_size_kb'] > 0
    file_path = data['file_path']
    assert os.path.exists(file_path)
    with open(file_path, 'rb') as f:
        header = f.read(4)
        assert header == b'%PDF'

@pytest.mark.asyncio
async def test_csv_report_generation(async_client: AsyncClient, setup_test_model):
    payload = {'title': 'Compliance Evidence Metrics Export', 'category': 'compliance', 'format': 'csv', 'parameters': {'auditor': 'Security Compliance Team'}}
    res = await async_client.post('/api/v1/reports/generate', json=payload)
    assert res.status_code == 201, res.text
    data = res.json()
    assert data['format'] == 'csv'
    assert data['status'] == 'ready'
    assert data['file_size_kb'] > 0
    file_path = data['file_path']
    assert os.path.exists(file_path)
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
        assert '=== ENHANCED NIDS AUDIT & VERIFICATION REPORT ===' in content
        assert '=== 1. ACTIVE MODEL SPECIFICATION ===' in content
        assert '=== 2. EMPIRICAL PERFORMANCE: VALIDATION VS TEST ===' in content
        assert 'Validation Partition' in content
        assert 'Test Partition' in content
        assert '=== 4. CONFUSION MATRIX (TEST EVALUATION) ===' in content
        assert '=== 7. SHAP GLOBAL FEATURE IMPORTANCE ===' in content
        assert '=== 8. REAL-TIME INTRUSION DETECTION SUMMARY ===' in content

@pytest.mark.asyncio
async def test_report_listing_and_download(async_client: AsyncClient, setup_test_model):
    list_res = await async_client.get('/api/v1/reports')
    assert list_res.status_code == 200, list_res.text
    reports = list_res.json()
    assert len(reports) >= 2
    rep = reports[0]
    dl_res = await async_client.get(f"/api/v1/reports/{rep['id']}/download")
    assert dl_res.status_code == 200, dl_res.text
    if rep['format'] == 'pdf':
        assert 'application/pdf' in dl_res.headers['content-type']
    elif rep['format'] == 'csv':
        assert 'text/csv' in dl_res.headers['content-type']
    assert len(dl_res.content) > 100
