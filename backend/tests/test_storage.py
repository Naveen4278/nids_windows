import pytest
from pathlib import Path
from backend.app.core.storage import StorageManager
from backend.app.config import settings

def test_storage_initialization():
    StorageManager.initialize_storage()
    for d in StorageManager.DIRECTORIES:
        assert (settings.STORAGE_ROOT / d).exists()

def test_storage_stats():
    stats = StorageManager.get_storage_stats()
    assert 'total_used_gb' in stats
    assert 'quota_max_gb' in stats
    assert stats['quota_max_gb'] == 20.0
    assert 'directory_usage_mb' in stats

def test_safe_path_resolution():
    path = StorageManager.resolve_safe_path('raw', 'kdd_cup_dataset.csv')
    assert path.name == 'kdd_cup_dataset.csv'
    assert 'raw' in str(path)

def test_path_traversal_prevention():
    with pytest.raises(ValueError):
        StorageManager.resolve_safe_path('raw', '../../../etc/passwd')
