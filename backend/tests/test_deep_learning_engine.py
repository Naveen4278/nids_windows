import os
import uuid
import pytest
import torch
import numpy as np
import pandas as pd
from httpx import AsyncClient, ASGITransport
from sklearn.datasets import make_classification
from backend.app.main import app
from backend.app.ml.deep_models import DeepLearningEngine, DLArchitecture, CNNLSTMDetector, CNNTransformerDetector, NetworkFlowSequenceDataset, PositionalEncoding

@pytest.fixture
def synthetic_flow_data():
    X, y = make_classification(n_samples=200, n_features=16, n_informative=10, n_classes=2, weights=[0.75, 0.25], random_state=42)
    feature_names = [f'flow_metric_{i}' for i in range(16)]
    df_X = pd.DataFrame(X, columns=feature_names)
    s_y = pd.Series(y, name='target')
    X_train = df_X.iloc[:120]
    y_train = s_y.iloc[:120]
    X_val = df_X.iloc[120:160]
    y_val = s_y.iloc[120:160]
    X_test = df_X.iloc[160:]
    y_test = s_y.iloc[160:]
    metadata = {'feature_names': feature_names, 'class_to_id': {'Normal': 0, 'Attack': 1}, 'id_to_class': {0: 'Normal', 1: 'Attack'}, 'target_mode': 'binary'}
    return (X_train, y_train, X_val, y_val, X_test, y_test, metadata)

def test_dl_architectures_specification():
    archs = DeepLearningEngine.get_supported_architectures()
    assert 'cnn_lstm' in archs
    assert 'cnn_transformer' in archs
    assert 'default_params' in archs['cnn_lstm']
    assert 'default_params' in archs['cnn_transformer']

def test_network_flow_sequence_dataset():
    features = np.random.randn(30, 8)
    labels = np.random.randint(0, 2, size=(30,))
    seq_len = 5
    dataset = NetworkFlowSequenceDataset(features, labels, seq_len=seq_len)
    assert len(dataset) == 30 - 5 + 1
    x_item, y_item = dataset[0]
    assert x_item.shape == (5, 8)
    assert isinstance(y_item, torch.Tensor)
    assert x_item.dtype == torch.float32
    np.testing.assert_allclose(x_item.numpy(), features[:5], atol=1e-05)
    assert y_item.item() == labels[4]

def test_cnn_lstm_architecture_forward():
    model = CNNLSTMDetector(in_features=16, num_classes=2, conv_channels=32, lstm_hidden=32, lstm_layers=1)
    model.eval()
    seq_input = torch.randn(4, 5, 16)
    out_seq = model(seq_input)
    assert out_seq.shape == (4, 2)
    single_input = torch.randn(4, 16)
    out_single = model(single_input)
    assert out_single.shape == (4, 2)

def test_cnn_transformer_architecture_forward():
    model = CNNTransformerDetector(in_features=16, num_classes=2, d_model=32, nhead=4, num_layers=1)
    model.eval()
    seq_input = torch.randn(4, 5, 16)
    out_seq = model(seq_input)
    assert out_seq.shape == (4, 2)
    single_input = torch.randn(4, 16)
    out_single = model(single_input)
    assert out_single.shape == (4, 2)

def test_deep_learning_training_and_evaluation_lifecycle(synthetic_flow_data):
    X_train, y_train, X_val, y_val, X_test, y_test, metadata = synthetic_flow_data
    result_lstm = DeepLearningEngine.train_and_evaluate(architecture='cnn_lstm', X_train=X_train, y_train=y_train, X_test=X_test, y_test=y_test, X_val=X_val, y_val=y_val, metadata=metadata, epochs=3, batch_size=32, seq_len=4, patience=2, device_preference='cpu', model_name='test_cnn_lstm')
    assert result_lstm['architecture_key'] == 'cnn_lstm'
    assert 0.0 <= result_lstm['accuracy'] <= 1.0
    assert 0.0 <= result_lstm['f1_score'] <= 1.0
    assert len(result_lstm['epoch_logs']) > 0
    assert result_lstm['verified'] is True
    assert os.path.isfile(result_lstm['artifact_path'])
    assert os.path.isfile(result_lstm['checkpoint_path'])
    result_trans = DeepLearningEngine.train_and_evaluate(architecture='cnn_transformer', X_train=X_train, y_train=y_train, X_test=X_test, y_test=y_test, X_val=X_val, y_val=y_val, metadata=metadata, epochs=3, batch_size=32, seq_len=4, patience=2, device_preference='cpu', model_name='test_cnn_transformer')
    assert result_trans['architecture_key'] == 'cnn_transformer'
    assert 0.0 <= result_trans['accuracy'] <= 1.0
    assert 0.0 <= result_trans['f1_score'] <= 1.0
    assert len(result_trans['epoch_logs']) > 0
    assert result_trans['verified'] is True
    assert os.path.isfile(result_trans['artifact_path'])

def test_device_resolution_and_fallback():
    dev_cpu, fallback = DeepLearningEngine.resolve_device('cpu')
    assert dev_cpu.type == 'cpu'
    assert fallback is False
    dev_pref, fallback = DeepLearningEngine.resolve_device('mps')
    if torch.backends.mps.is_available() and torch.backends.mps.is_built():
        assert dev_pref.type == 'mps'
    else:
        assert dev_pref.type == 'cpu'

def test_predict_flow_with_saved_pytorch_bundle(synthetic_flow_data):
    X_train, y_train, X_val, y_val, X_test, y_test, metadata = synthetic_flow_data
    train_res = DeepLearningEngine.train_and_evaluate(architecture='cnn_lstm', X_train=X_train, y_train=y_train, X_test=X_test, y_test=y_test, metadata=metadata, epochs=2, batch_size=32, device_preference='cpu', model_name='test_predict_bundle')
    sample_dict = {col: float(X_test.iloc[0][col]) for col in X_test.columns}
    infer_res = DeepLearningEngine.predict_flow(model_artifact_path=train_res['artifact_path'], input_data=sample_dict, device_preference='cpu')
    assert infer_res['total_samples'] == 1
    assert len(infer_res['predictions']) == 1
    p = infer_res['predictions'][0]
    assert 'predicted_id' in p
    assert 'predicted_label' in p
    assert isinstance(p['is_attack'], bool)
    assert len(p['confidence_scores']) == 2

@pytest.mark.asyncio
async def test_dl_training_api_end_to_end():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as ac:
        arch_res = await ac.get('/api/v1/training/dl/architectures')
        assert arch_res.status_code == 200
        assert 'cnn_lstm' in arch_res.json()
        assert 'cnn_transformer' in arch_res.json()
        runs_res = await ac.get('/api/v1/datasets/preprocessing/runs')
        assert runs_res.status_code == 200
        runs = runs_res.json()
        assert len(runs) > 0
        run_id = runs[0]['id']
        train_payload = {'name': f'Integration-CNN-LSTM-{uuid.uuid4().hex[:6]}', 'preprocessing_run_id': run_id, 'architecture': 'cnn_lstm', 'epochs': 2, 'batch_size': 64, 'learning_rate': 0.001, 'seq_len': 4, 'device_preference': 'mps', 'version_string': 'v1.0.0'}
        train_res = await ac.post('/api/v1/training/dl/train?wait=true', json=train_payload)
        assert train_res.status_code == 202
        body = train_res.json()
        assert body['status'] == 'completed'
        res_data = body['result']
        assert res_data['verified'] is True
        assert len(res_data['epoch_logs']) == 2
        model_id = res_data['model_id']
        version_id = res_data['model_version_id']
        active_before = await ac.get('/api/v1/models/active')
        prev_m = active_before.json().get('version', {}).get('model_id') if active_before.status_code == 200 else None
        prev_v = active_before.json().get('version', {}).get('id') if active_before.status_code == 200 else None
        act_res = await ac.post(f'/api/v1/models/{model_id}/versions/{version_id}/activate')
        assert act_res.status_code == 200
        assert act_res.json()['is_current'] is True
        infer_payload = {'dur': 0.002, 'spkts': 8, 'dpkts': 6, 'sbytes': 500, 'dbytes': 1000, 'rate': 180.0, 'sttl': 64}
        predict_res = await ac.post('/api/v1/models/predict', json=infer_payload)
        assert predict_res.status_code == 200
        p_data = predict_res.json()
        assert p_data['total_samples'] == 1
        assert 'predicted_label' in p_data['predictions'][0]
        if prev_m and prev_v:
            await ac.post(f'/api/v1/models/{prev_m}/versions/{prev_v}/activate')

