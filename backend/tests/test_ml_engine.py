import os
import uuid
import pytest
import numpy as np
import pandas as pd
from httpx import AsyncClient, ASGITransport
from sklearn.datasets import make_classification
from backend.app.main import app
from backend.app.ml.classical_models import ClassicalMLEngine, MLAlgorithm, ALGORITHM_CONFIGS, _TRAINING_CONCURRENCY_LOCK
from backend.app.database.models.model import ModelEntity, ModelVersionModel, ActiveModelModel, ModelStatus
from backend.app.database.models.preprocessing import PreprocessingRunModel, PreprocessingStatus
from backend.app.database.session import AsyncSessionLocal
from backend.app.core.storage import StorageManager

@pytest.fixture
def synthetic_partitions(tmp_path):
    X, y = make_classification(n_samples=300, n_features=12, n_informative=8, n_classes=2, weights=[0.7, 0.3], random_state=42)
    feature_names = [f'flow_feat_{i}' for i in range(12)]
    df = pd.DataFrame(X, columns=feature_names)
    df['target'] = y
    train_df = df.iloc[:200]
    test_df = df.iloc[200:]
    parquet_dir = str(tmp_path / 'prep_synthetic')
    os.makedirs(parquet_dir, exist_ok=True)
    train_df.to_parquet(os.path.join(parquet_dir, 'train.parquet'), index=False)
    test_df.to_parquet(os.path.join(parquet_dir, 'test.parquet'), index=False)
    metadata = {'feature_names': feature_names, 'class_to_id': {'Normal': 0, 'Attack': 1}, 'id_to_class': {0: 'Normal', 1: 'Attack'}, 'target_mode': 'binary'}
    return (parquet_dir, metadata, train_df.drop(columns=['target']), train_df['target'], test_df.drop(columns=['target']), test_df['target'])

def test_algorithm_configs_completeness():
    algos = ClassicalMLEngine.get_supported_algorithms()
    assert 'decision_tree' in algos
    assert 'random_forest' in algos
    assert 'gradient_boosting' in algos
    assert 'mlp' in algos
    for algo_key, spec in algos.items():
        assert 'name' in spec
        assert 'description' in spec
        assert 'default_params' in spec
        assert 'param_grid' in spec

def test_all_four_algorithms_training_and_evaluation(synthetic_partitions):
    _, meta, X_train, y_train, X_test, y_test = synthetic_partitions
    for algo in [MLAlgorithm.DECISION_TREE.value, MLAlgorithm.RANDOM_FOREST.value, MLAlgorithm.GRADIENT_BOOSTING.value, MLAlgorithm.MLP.value]:
        result = ClassicalMLEngine.train_and_evaluate(algorithm=algo, X_train=X_train, y_train=y_train, X_test=X_test, y_test=y_test, metadata=meta, tune_hyperparameters=False, model_name=f'test_{algo}', version_string='v1.0.0')
        assert result['algorithm'] == algo
        assert 0.0 <= result['accuracy'] <= 1.0
        assert 0.0 <= result['precision'] <= 1.0
        assert 0.0 <= result['recall'] <= 1.0
        assert 0.0 <= result['f1_score'] <= 1.0
        assert 0.0 <= result['macro_f1'] <= 1.0
        assert 0.0 <= result['weighted_f1'] <= 1.0
        assert result['training_time_seconds'] > 0
        assert result['latency_ms'] >= 0
        assert len(result['confusion_matrix']) == 2
        assert '0' in result['per_class_metrics']
        assert '1' in result['per_class_metrics']
        assert result['verified'] is True
        assert os.path.isfile(result['artifact_path'])
        assert len(result['sha256_checksum']) == 64

def test_hyperparameter_optimization_grid_search(synthetic_partitions):
    _, meta, X_train, y_train, X_test, y_test = synthetic_partitions
    result = ClassicalMLEngine.train_and_evaluate(algorithm='decision_tree', X_train=X_train, y_train=y_train, X_test=X_test, y_test=y_test, metadata=meta, tune_hyperparameters=True, cv_folds=3, model_name='test_tuned_dt')
    assert result['best_cv_score'] is not None
    assert 0.0 <= result['best_cv_score'] <= 1.0
    assert 'criterion' in result['hyperparameters']
    assert 'max_depth' in result['hyperparameters']
    assert result['verified'] is True

def test_zero_leakage_and_schema_isolation(synthetic_partitions):
    _, meta, X_train, y_train, X_test, y_test = synthetic_partitions
    bad_X_test = X_test.drop(columns=[X_test.columns[0]])
    with pytest.raises(ValueError, match='Feature mismatch between training and test sets'):
        ClassicalMLEngine.train_and_evaluate(algorithm='random_forest', X_train=X_train, y_train=y_train, X_test=bad_X_test, y_test=y_test, metadata=meta)

def test_model_reload_and_prediction_verification(synthetic_partitions):
    _, meta, X_train, y_train, X_test, y_test = synthetic_partitions
    train_res = ClassicalMLEngine.train_and_evaluate(algorithm='random_forest', X_train=X_train, y_train=y_train, X_test=X_test, y_test=y_test, metadata=meta, model_name='test_rf_predict')
    sample_dict = {col: float(X_test.iloc[0][col]) for col in X_test.columns}
    infer_res = ClassicalMLEngine.predict_flow(model_artifact_path=train_res['artifact_path'], input_data=sample_dict)
    assert infer_res['total_samples'] == 1
    assert len(infer_res['predictions']) == 1
    pred = infer_res['predictions'][0]
    assert 'predicted_id' in pred
    assert 'predicted_label' in pred
    assert isinstance(pred['is_attack'], bool)
    assert pred['confidence_scores'] is not None

@pytest.mark.asyncio
async def test_ml_training_api_end_to_end():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as ac:
        algos_res = await ac.get('/api/v1/training/ml/algorithms')
        assert algos_res.status_code == 200
        assert 'random_forest' in algos_res.json()
        runs_res = await ac.get('/api/v1/datasets/preprocessing/runs')
        assert runs_res.status_code == 200
        runs = runs_res.json()
        assert len(runs) > 0
        run_id = runs[0]['id']
        train_payload = {'name': f'Integration-DT-{uuid.uuid4().hex[:6]}', 'preprocessing_run_id': run_id, 'algorithm': 'decision_tree', 'tune_hyperparameters': False, 'version_string': 'v1.0.0'}
        train_res = await ac.post('/api/v1/training/ml/train?wait=true', json=train_payload)
        assert train_res.status_code == 202
        body = train_res.json()
        assert body['status'] == 'completed'
        res_data = body['result']
        assert res_data['accuracy'] >= 0.5
        assert res_data['verified'] is True
        model_id = res_data['model_id']
        version_id = res_data['model_version_id']
        active_before = await ac.get('/api/v1/models/active')
        prev_m = active_before.json().get('version', {}).get('model_id') if active_before.status_code == 200 else None
        prev_v = active_before.json().get('version', {}).get('id') if active_before.status_code == 200 else None
        act_res = await ac.post(f'/api/v1/models/{model_id}/versions/{version_id}/activate')
        assert act_res.status_code == 200
        assert act_res.json()['is_current'] is True
        infer_payload = {'dur': 0.005, 'spkts': 12, 'dpkts': 10, 'sbytes': 800, 'dbytes': 1400, 'rate': 150.0, 'sttl': 64}
        predict_res = await ac.post('/api/v1/models/predict', json=infer_payload)
        assert predict_res.status_code == 200
        p_data = predict_res.json()
        assert p_data['total_samples'] == 1
        assert 'predicted_label' in p_data['predictions'][0]
        if prev_m and prev_v:
            await ac.post(f'/api/v1/models/{prev_m}/versions/{prev_v}/activate')
