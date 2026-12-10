import os
import torch
import pytest
import numpy as np
import pandas as pd
from httpx import AsyncClient, ASGITransport
from backend.app.main import app
from backend.app.preprocessing.pipeline import EnhancedPreprocessingPipeline
from backend.app.preprocessing.leakage import LeakageDetector, DataLeakageException
from backend.app.preprocessing.runner import PreprocessingEngine

def test_leakage_detector_isolation_and_exception():
    train_idx = {0, 1, 2, 3, 4}
    val_idx = {5, 6}
    test_idx = {7, 8}
    audit = LeakageDetector.verify_split_isolation(train_idx, val_idx, test_idx)
    assert audit['isolation_verified'] is True
    assert audit['train_val_overlap_count'] == 0
    leaked_val_idx = {4, 5, 6}
    with pytest.raises(DataLeakageException):
        LeakageDetector.verify_split_isolation(train_idx, leaked_val_idx, test_idx)

def test_unseen_categories_handling():
    df_train = pd.DataFrame({'proto': ['tcp', 'udp', 'tcp', 'udp'], 'service': ['http', 'dns', 'http', 'dns'], 'duration': [0.1, 0.5, 0.2, 0.4], 'bytes': [1000, 200, 1500, 300]})
    y_train = pd.Series(['BENIGN', 'BENIGN', 'ATTACK', 'ATTACK'])
    pipeline = EnhancedPreprocessingPipeline(scaler_type='standard', encoding_type='onehot', imputation_strategy='median', target_mode='binary')
    pipeline.fit(df_train, y_train)
    df_test = pd.DataFrame({'proto': ['sctp', 'tcp'], 'service': ['gopher', 'http'], 'duration': [0.3, 0.2], 'bytes': [500, 1200]})
    X_test_trans = pipeline.transform(df_test)
    assert isinstance(X_test_trans, np.ndarray)
    assert X_test_trans.shape[0] == 2
    assert X_test_trans.shape[1] == len(pipeline.final_feature_names_)

def test_missing_and_infinite_values_handling():
    df_train = pd.DataFrame({'proto': ['tcp', 'udp', 'tcp', 'udp'], 'duration': [0.1, 0.2, 0.3, 10.0], 'bytes': [100.0, 200.0, 300.0, 5000.0]})
    y_train = pd.Series(['BENIGN', 'BENIGN', 'ATTACK', 'ATTACK'])
    pipeline = EnhancedPreprocessingPipeline(scaler_type='robust', encoding_type='onehot', imputation_strategy='median', target_mode='binary')
    pipeline.fit(df_train, y_train)
    df_corrupted = pd.DataFrame({'proto': ['tcp', None], 'duration': [np.inf, np.nan], 'bytes': [np.nan, -np.inf]})
    X_clean = pipeline.transform(df_corrupted)
    assert not np.isnan(X_clean).any(), 'Transformed output must not contain NaNs'
    assert not np.isinf(X_clean).any(), 'Transformed output must not contain infinite values'

def test_invalid_labels_and_multiclass_mapping():
    df_train = pd.DataFrame({'duration': [0.1, 0.2, 0.3, 0.4, 0.5], 'bytes': [100, 200, 300, 400, 500]})
    y_train = pd.Series(['Normal', 'DoS', 'PortScan', 'BruteForce', 'Normal'])
    pipeline = EnhancedPreprocessingPipeline(scaler_type='standard', encoding_type='onehot', imputation_strategy='median', target_mode='multiclass')
    pipeline.fit(df_train, y_train)
    assert pipeline.class_to_id_['Normal'] == 0
    assert len(pipeline.class_to_id_) == 4
    y_test_unseen = pd.Series(['Normal', 'DoS', 'UnknownZeroDayExploit', None])
    y_test_trans = pipeline.transform_target(y_test_unseen)
    assert y_test_trans[0] == 0
    assert y_test_trans[1] == pipeline.class_to_id_['DoS']
    assert y_test_trans[2] in pipeline.id_to_class_
    assert y_test_trans[3] == 0

def test_inconsistent_feature_schemas_and_exact_ordering():
    df_train = pd.DataFrame({'col_a': [1.0, 2.0, 3.0], 'col_b': [10.0, 20.0, 30.0], 'col_c': [100.0, 200.0, 300.0]})
    y_train = pd.Series(['BENIGN', 'BENIGN', 'ATTACK'])
    pipeline = EnhancedPreprocessingPipeline(scaler_type='standard', feature_selection_strategy='none')
    pipeline.fit(df_train, y_train)
    expected_order = pipeline.final_feature_names_
    df_incoming = pd.DataFrame({'unneeded_extra_col': [999, 999], 'col_c': [150.0, 250.0], 'col_a': [1.5, 2.5]})
    X_transformed = pipeline.transform(df_incoming)
    assert X_transformed.shape[1] == len(expected_order)
    LeakageDetector.verify_feature_ordering(expected_order, expected_order, expected_order)

@pytest.mark.asyncio
async def test_end_to_end_preprocessing_api_and_parquet_export():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as client:
        acq_res = await client.post('/api/v1/datasets/acquire', json={'catalog_id': 'unsw-nb15', 'sample_only': True})
        assert acq_res.status_code == 201
        dataset_id = acq_res.json()['id']
        prep_payload = {'scaler_type': 'robust', 'encoding_type': 'onehot', 'imputation_strategy': 'median', 'target_mode': 'binary', 'feature_selection_strategy': 'variance_threshold', 'imbalance_strategy': 'class_weight', 'train_ratio': 0.7, 'val_ratio': 0.15, 'test_ratio': 0.15}
        res = await client.post(f'/api/v1/datasets/{dataset_id}/preprocess', json=prep_payload)
        assert res.status_code in [200, 202]
        run_data = res.json()
        assert run_data['status'] == 'completed'
        assert run_data['leakage_check_passed'] is True
        assert run_data['feature_count_out'] > 30
        assert run_data['train_records_count'] > 1000
        assert run_data['val_records_count'] > 0
        assert run_data['test_records_count'] > 0
        parquet_dir = run_data['output_parquet_dir']
        train_p = os.path.join(parquet_dir, 'train.parquet')
        val_p = os.path.join(parquet_dir, 'val.parquet')
        test_p = os.path.join(parquet_dir, 'test.parquet')
        assert os.path.exists(train_p)
        assert os.path.exists(val_p)
        assert os.path.exists(test_p)
        df_train_parquet = pd.read_parquet(train_p)
        assert len(df_train_parquet) == run_data['train_records_count']
        assert 'target' in df_train_parquet.columns
        tensors_path = run_data['output_tensor_path']
        assert os.path.exists(tensors_path)
        tensor_dict = torch.load(tensors_path, weights_only=False)
        assert 'X_train' in tensor_dict
        assert 'y_train' in tensor_dict
        assert 'class_weights' in tensor_dict
        assert tensor_dict['X_train'].dtype == torch.float32
        assert tensor_dict['y_train'].dtype == torch.long
        artifact_path = run_data['preprocessor_artifact_path']
        assert os.path.exists(artifact_path)
        loaded_pipeline = EnhancedPreprocessingPipeline.load(artifact_path)
        assert loaded_pipeline.is_fitted is True
        history_res = await client.get('/api/v1/datasets/preprocessing/runs')
        assert history_res.status_code == 200
        runs = history_res.json()
        assert any((r['id'] == run_data['id'] for r in runs))

def test_content_and_session_leakage_audit():
    df_train = pd.DataFrame({'bytes': [100.0, 200.0], 'duration': [0.1, 0.2]})
    df_val = pd.DataFrame({'bytes': [200.0, 300.0], 'duration': [0.2, 0.3]})
    df_test = pd.DataFrame({'bytes': [400.0, 500.0], 'duration': [0.4, 0.5]})
    content_audit = LeakageDetector.audit_content_leakage(df_train, df_val, df_test)
    assert content_audit['train_val_duplicate_count'] == 1
    assert content_audit['train_test_duplicate_count'] == 0
    assert content_audit['content_leakage_detected'] is True

    raw_df = pd.DataFrame({
        'src_ip': ['10.0.0.1', '10.0.0.2', '10.0.0.3', '10.0.0.1'],
        'dst_ip': ['192.168.1.1', '192.168.1.2', '192.168.1.3', '192.168.1.1'],
        'sport': [5000, 5001, 5002, 5000],
        'dsport': [80, 443, 80, 80],
        'proto': ['tcp', 'tcp', 'udp', 'tcp'],
        'time': [100.0, 200.0, 300.0, 400.0]
    })
    session_audit = LeakageDetector.audit_session_and_host_leakage(raw_df, {1, 3}, {0}, {2})
    assert session_audit['src_host_overlap_count'] == 1
    assert session_audit['session_overlap_count'] == 1
    assert session_audit['temporal_leakage_detected'] is True

