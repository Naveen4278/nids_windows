import os
import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from backend.app.main import app
from backend.app.database.session import AsyncSessionLocal
from backend.app.database.models.model import ModelEntity, ModelVersionModel, ModelMetricModel, ActiveModelModel, ModelStatus
from backend.app.database.models.selection_history import ModelSelectionHistoryModel, SelectionActionType
from backend.app.ml.selection_engine import ModelSelectionEngine
from backend.app.core.storage import StorageManager

@pytest.fixture
async def setup_test_models():
    async with AsyncSessionLocal() as session:
        model_entity = ModelEntity(name=f'Test-Ensemble-{uuid.uuid4().hex[:6]}', category='machine_learning', architecture='Random Forest', framework='scikit-learn', description='Test ensemble for selection engine tests')
        session.add(model_entity)
        await session.flush()
        good_artifact_path = StorageManager.resolve_safe_path('models', f'test_good_{uuid.uuid4().hex[:6]}.joblib')
        with open(good_artifact_path, 'wb') as f:
            f.write(b'MOCK_MODEL_WEIGHTS_VALID')
        second_artifact_path = StorageManager.resolve_safe_path('models', f'test_second_{uuid.uuid4().hex[:6]}.joblib')
        with open(second_artifact_path, 'wb') as f:
            f.write(b'MOCK_MODEL_WEIGHTS_SECOND')
        ver_a = ModelVersionModel(model_id=model_entity.id, version_string='v1.0.0', artifact_path=str(good_artifact_path), sha256_checksum='a' * 64, file_size_mb=1.5, hyperparameters={'preprocessing_run_id': 'prep-run-alpha'}, status=ModelStatus.CANDIDATE)
        session.add(ver_a)
        await session.flush()
        metrics_a = ModelMetricModel(model_version_id=ver_a.id, accuracy=0.965, precision=0.96, recall=0.995, f1_score=0.977, latency_ms=2.1, per_class_metrics={'macro_f1': 0.975, 'minority_recall': 0.995, 'best_val_accuracy': 0.97, 'epoch_logs': [{'train_accuracy': 98.0, 'val_accuracy': 97.0}]})
        session.add(metrics_a)
        ver_b = ModelVersionModel(model_id=model_entity.id, version_string='v1.1.0', artifact_path=str(second_artifact_path), sha256_checksum='b' * 64, file_size_mb=0.4, hyperparameters={'preprocessing_run_id': 'prep-run-alpha'}, status=ModelStatus.CANDIDATE)
        session.add(ver_b)
        await session.flush()
        metrics_b = ModelMetricModel(model_version_id=ver_b.id, accuracy=0.95, precision=0.94, recall=0.945, f1_score=0.942, latency_ms=0.15, per_class_metrics={'macro_f1': 0.942, 'minority_recall': 0.945, 'best_val_accuracy': 0.945, 'epoch_logs': [{'train_accuracy': 95.0, 'val_accuracy': 94.5}]})
        session.add(metrics_b)
        failed_path = StorageManager.resolve_safe_path('models', f'test_failed_{uuid.uuid4().hex[:6]}.joblib')
        with open(failed_path, 'wb') as f:
            f.write(b'MOCK_FAILED')
        ver_failed = ModelVersionModel(model_id=model_entity.id, version_string='v0.0.1', artifact_path=str(failed_path), sha256_checksum='c' * 64, file_size_mb=1.0, hyperparameters={'preprocessing_run_id': 'prep-run-alpha'}, status=ModelStatus.CANDIDATE)
        session.add(ver_failed)
        await session.flush()
        metrics_failed = ModelMetricModel(model_version_id=ver_failed.id, accuracy=0.3, precision=0.25, recall=0.2, f1_score=0.22, latency_ms=5.0, per_class_metrics={'macro_f1': 0.22, 'minority_recall': 0.2, 'best_val_accuracy': 0.28})
        session.add(metrics_failed)
        missing_path = '/nonexistent/data/models/missing_model_test.joblib'
        ver_missing = ModelVersionModel(model_id=model_entity.id, version_string='v0.0.2', artifact_path=missing_path, sha256_checksum='d' * 64, file_size_mb=1.0, hyperparameters={}, status=ModelStatus.CANDIDATE)
        session.add(ver_missing)
        await session.flush()
        metrics_missing = ModelMetricModel(model_version_id=ver_missing.id, accuracy=0.99, precision=0.99, recall=0.99, f1_score=0.99, latency_ms=1.0, per_class_metrics={'macro_f1': 0.99, 'minority_recall': 0.99, 'best_val_accuracy': 0.99})
        session.add(metrics_missing)
        await session.commit()
        yield {'model_id': str(model_entity.id), 'ver_a_id': str(ver_a.id), 'ver_b_id': str(ver_b.id), 'ver_failed_id': str(ver_failed.id), 'ver_missing_id': str(ver_missing.id), 'artifacts': [good_artifact_path, second_artifact_path, failed_path]}
        for p in [good_artifact_path, second_artifact_path, failed_path]:
            if os.path.isfile(p):
                try:
                    os.remove(p)
                except OSError:
                    pass

@pytest.mark.asyncio
async def test_get_selection_policies(async_client: AsyncClient):
    res = await async_client.get('/api/v1/models/selection/policies')
    assert res.status_code == 200
    policies = res.json()
    assert 'balanced' in policies
    assert 'high_recall' in policies
    assert 'low_latency' in policies
    for name, p in policies.items():
        assert 'weights' in p
        total_w = sum(p['weights'].values())
        assert abs(total_w - 1.0) < 0.0001

@pytest.mark.asyncio
async def test_compare_and_rank_models(async_client: AsyncClient, setup_test_models):
    res = await async_client.post('/api/v1/models/compare/evaluate', json={'policy': 'balanced'})
    assert res.status_code == 200
    data = res.json()
    assert data['policy'] == 'balanced'
    assert data['total_models_evaluated'] >= 4
    assert data['eligible_models_count'] >= 2
    assert data['top_selected_model'] is not None
    top = data['top_selected_model']
    assert top['is_eligible'] is True
    assert 'explanation' in top
    assert top['score'] > 0.0
    res_lat = await async_client.post('/api/v1/models/compare/evaluate', json={'policy': 'low_latency'})
    assert res_lat.status_code == 200
    data_lat = res_lat.json()
    assert data_lat['policy_weights']['latency'] >= 0.35

@pytest.mark.asyncio
async def test_anti_accuracy_guard(async_client: AsyncClient):
    res = await async_client.post('/api/v1/models/compare/evaluate', json={'policy': 'custom', 'custom_weights': {'accuracy': 1.0, 'macro_f1': 0.0, 'minority_recall': 0.0}})
    assert res.status_code == 200
    data = res.json()
    norm_w = data['policy_weights']
    assert norm_w.get('accuracy', 0.0) <= 0.15
    assert norm_w.get('macro_f1', 0.0) > 0.2
    assert norm_w.get('minority_recall', 0.0) > 0.2

@pytest.mark.asyncio
async def test_validation_failure_gate(async_client: AsyncClient, setup_test_models):
    setup = setup_test_models
    res = await async_client.post('/api/v1/models/compare/evaluate', json={'policy': 'balanced'})
    assert res.status_code == 200
    rankings = res.json()['rankings']
    failed_cand = next((m for m in rankings if m['version_id'] == setup['ver_failed_id']), None)
    assert failed_cand is not None
    assert failed_cand['is_eligible'] is False
    assert 'failed validation threshold' in failed_cand['rejection_reason']
    missing_cand = next((m for m in rankings if m['version_id'] == setup['ver_missing_id']), None)
    assert missing_cand is not None
    assert missing_cand['is_eligible'] is False
    assert 'missing on disk' in missing_cand['rejection_reason']
    res_act = await async_client.post('/api/v1/models/selection/activate', json={'model_version_id': setup['ver_failed_id'], 'environment': 'production', 'policy': 'manual'})
    assert res_act.status_code == 400
    assert 'failed validation threshold' in res_act.json()['detail']

@pytest.mark.asyncio
async def test_preprocessing_compatibility_check(async_client: AsyncClient, setup_test_models):
    setup = setup_test_models
    res = await async_client.post('/api/v1/models/compare/evaluate', json={'policy': 'balanced', 'preprocessor_run_id': 'prep-run-incompatible-beta'})
    assert res.status_code == 200
    rankings = res.json()['rankings']
    cand_a = next((m for m in rankings if m['version_id'] == setup['ver_a_id']), None)
    assert cand_a is not None
    assert cand_a['is_compatible'] is False
    assert 'Trained on different preprocessing partition' in cand_a['compatibility_warning']

@pytest.mark.asyncio
async def test_model_activation_and_rollback(async_client: AsyncClient, setup_test_models):
    setup = setup_test_models
    res_act_a = await async_client.post('/api/v1/models/selection/activate', json={'model_version_id': setup['ver_a_id'], 'environment': 'production', 'policy': 'high_recall', 'reason': 'Promoting Version A high recall champion'})
    assert res_act_a.status_code == 200
    data_a = res_act_a.json()
    assert data_a['status'] == 'success'
    assert data_a['model_version_id'] == setup['ver_a_id']
    res_act_b = await async_client.post('/api/v1/models/selection/activate', json={'model_version_id': setup['ver_b_id'], 'environment': 'production', 'policy': 'low_latency', 'reason': 'Promoting Version B low latency champion'})
    assert res_act_b.status_code == 200
    data_b = res_act_b.json()
    assert data_b['model_version_id'] == setup['ver_b_id']
    assert data_b['previous_version_id'] == setup['ver_a_id']
    res_rollback = await async_client.post('/api/v1/models/selection/rollback', json={'environment': 'production'})
    assert res_rollback.status_code == 200
    data_rb = res_rollback.json()
    assert data_rb['status'] == 'success'
    assert data_rb['model_version_id'] == setup['ver_a_id']
    assert data_rb['action_type'] == 'rollback'
    res_hist = await async_client.get('/api/v1/models/selection/history?limit=10')
    assert res_hist.status_code == 200
    history = res_hist.json()
    assert len(history) >= 3
    latest = history[0]
    assert latest['action_type'] == 'rollback'
    assert latest['selected_model']['version_id'] == setup['ver_a_id']
