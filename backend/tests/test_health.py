import pytest
import torch
from backend.app.core.hardware import HardwareGovernor

@pytest.mark.asyncio
async def test_health_endpoint(async_client):
    response = await async_client.get('/api/health')
    assert response.status_code == 200
    data = response.json()
    assert data['status'] in ['healthy', 'degraded']
    assert data['database_connected'] is True
    assert 'deep_learning' in data
    assert data['deep_learning']['framework'] == 'PyTorch'
    assert data['deep_learning']['mps_available'] == torch.backends.mps.is_available()
    assert data['deep_learning']['active_device'] == str(HardwareGovernor.get_deep_learning_device())
    assert 'ram' in data
    assert data['ram']['total_gb'] > 14.0
    assert 'storage' in data
    assert data['storage']['quota_max_gb'] == 20.0

@pytest.mark.asyncio
async def test_root_endpoint(async_client):
    response = await async_client.get('/')
    assert response.status_code == 200
    data = response.json()
    assert data['status'] == 'online'
    assert data['hardware_accelerator'] == str(HardwareGovernor.get_deep_learning_device())
