import pytest
import torch
from backend.app.core.hardware import HardwareGovernor

def test_hardware_device_matches_available_accelerator():
    device = HardwareGovernor.get_deep_learning_device()
    assert device.type in {'cpu', 'cuda', 'mps'}
    if device.type == 'mps':
        assert torch.backends.mps.is_available() and torch.backends.mps.is_built()
    elif device.type == 'cuda':
        assert torch.cuda.is_available()

def test_hardware_info_structure():
    info = HardwareGovernor.get_hardware_info()
    assert 'platform' in info
    assert 'ram' in info
    assert 'disk' in info
    assert 'deep_learning' in info
    assert info['deep_learning']['mps_available'] == torch.backends.mps.is_available()
    assert info['deep_learning']['mps_built'] == torch.backends.mps.is_built()
    assert info['ram']['total_gb'] > 14.0

def test_resource_precheck():
    ok, reason = HardwareGovernor.check_resources_for_job(estimated_ram_gb=0.5, estimated_disk_gb=0.1)
    assert ok is True
