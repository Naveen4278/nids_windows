import os
import shutil
from pathlib import Path
from typing import Dict, Any, List
from backend.app.config import settings
from backend.app.exceptions import StorageQuotaException
from backend.app.logging_config import logger

class StorageManager:
    DIRECTORIES = ['raw', 'processed', 'models', 'checkpoints', 'reports', 'logs']

    @classmethod
    def initialize_storage(cls) -> None:
        for d in cls.DIRECTORIES:
            target = settings.STORAGE_ROOT / d
            target.mkdir(parents=True, exist_ok=True)
        logger.info(f'Storage architecture initialized at {settings.STORAGE_ROOT.resolve()}')

    @classmethod
    def get_dir_size_bytes(cls, path: Path) -> int:
        total = 0
        if not path.exists():
            return 0
        for entry in os.scandir(path):
            if entry.is_file(follow_symlinks=False):
                total += entry.stat().st_size
            elif entry.is_dir(follow_symlinks=False):
                total += cls.get_dir_size_bytes(Path(entry.path))
        return total

    @classmethod
    def get_storage_stats(cls) -> Dict[str, Any]:
        cls.initialize_storage()
        usage_by_dir: Dict[str, float] = {}
        total_used_bytes = 0
        for d in cls.DIRECTORIES:
            dir_path = settings.STORAGE_ROOT / d
            size_b = cls.get_dir_size_bytes(dir_path)
            usage_by_dir[d] = round(size_b / 1024 ** 2, 2)
            total_used_bytes += size_b
        total_used_gb = round(total_used_bytes / 1024 ** 3, 3)
        max_quota_gb = settings.MAX_STORAGE_GB
        return {'root_path': str(settings.STORAGE_ROOT.resolve()), 'total_used_mb': round(total_used_bytes / 1024 ** 2, 2), 'total_used_gb': total_used_gb, 'quota_max_gb': max_quota_gb, 'quota_usage_percent': round(total_used_gb / max_quota_gb * 100, 2) if max_quota_gb > 0 else 0, 'directory_usage_mb': usage_by_dir}

    @classmethod
    def check_quota_for_write(cls, incoming_bytes: int=0) -> None:
        stats = cls.get_storage_stats()
        incoming_gb = incoming_bytes / 1024 ** 3
        if stats['total_used_gb'] + incoming_gb > settings.MAX_STORAGE_GB:
            raise StorageQuotaException(f"Application storage quota exceeded ({stats['total_used_gb']:.2f} GB used + {incoming_gb:.2f} GB incoming > {settings.MAX_STORAGE_GB:.2f} GB limit).")

    @classmethod
    def resolve_safe_path(cls, category: str, filename: str) -> Path:
        if not filename or '\x00' in filename:
            raise ValueError('Invalid filename: contains null bytes or empty string.')
        if category not in cls.DIRECTORIES:
            raise ValueError(f"Invalid storage category '{category}'. Must be one of {cls.DIRECTORIES}")
        if '..' in filename or filename.startswith('/') or filename.startswith('\\'):
            raise ValueError('Path traversal attempt detected.')
        target_dir = (settings.STORAGE_ROOT / category).resolve()
        target_path = (target_dir / filename).resolve()
        try:
            target_path.relative_to(target_dir)
        except ValueError:
            raise ValueError('Path traversal attempt detected: resolved path outside target category directory.')
        return target_path

    @classmethod
    def prune_old_checkpoints(cls, model_id: str, keep_latest_k: int=3) -> List[str]:
        ck_dir = settings.checkpoints_dir
        if not ck_dir.exists():
            return []
        checkpoints = sorted([p for p in ck_dir.glob(f'{model_id}_epoch_*.pt')], key=lambda x: x.stat().st_mtime, reverse=True)
        removed = []
        for old_ck in checkpoints[keep_latest_k:]:
            try:
                old_ck.unlink()
                removed.append(old_ck.name)
                logger.info(f'Pruned checkpoint to save storage: {old_ck.name}')
            except Exception as e:
                logger.warning(f'Failed to delete old checkpoint {old_ck}: {e}')
        return removed
