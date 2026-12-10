import pytest
import uuid

@pytest.mark.asyncio
async def test_models_and_registry(async_client):
    run_id = uuid.uuid4().hex[:6]
    m_payload = {'name': f'Integration-PyTorch-ResNet-{run_id}', 'category': 'deep_learning', 'architecture': 'Residual 1D-CNN', 'framework': 'pytorch', 'description': 'Integration test model'}
    res = await async_client.post('/api/v1/models', json=m_payload)
    assert res.status_code == 201
    model = res.json()
    assert model['name'] == m_payload['name']
    model_id = model['id']
    v_payload = {'version_string': 'v1.0.0', 'artifact_path': 'data/models/integration_resnet.pt', 'file_size_mb': 14.5, 'metrics': {'accuracy': 0.89, 'precision': 0.888, 'recall': 0.894, 'f1_score': 0.891, 'latency_ms': 1.7}}
    v_res = await async_client.post(f'/api/v1/models/{model_id}/versions', json=v_payload)
    assert v_res.status_code == 201
    version = v_res.json()
    assert version['version_string'] == 'v1.0.0'
    assert version['metrics']['accuracy'] == 0.89
    version_id = version['id']
    list_res = await async_client.get('/api/v1/models')
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1
    act_res = await async_client.post(f'/api/v1/models/{model_id}/versions/{version_id}/activate')
    assert act_res.status_code == 200
    active_data = act_res.json()
    assert active_data['is_current'] is True
    assert active_data['model_version_id'] == version_id
    curr_res = await async_client.get('/api/v1/models/active')
    assert curr_res.status_code == 200
    curr_data = curr_res.json()
    assert curr_data['model_version_id'] == version_id
