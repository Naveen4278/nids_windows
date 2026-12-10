import os
import platform
import psutil
import torch
from typing import Dict, Any, Tuple
from backend.app.config import settings
from backend.app.exceptions import ResourceLimitExceededException
from backend.app.logging_config import logger

class HardwareGovernor:

    @staticmethod
    def get_clean_processor_name() -> str:
        if platform.system() == 'Darwin':
            try:
                import subprocess
                out = subprocess.check_output(['sysctl', '-n', 'machdep.cpu.brand_string']).decode().strip()
                if out:
                    return out
            except Exception:
                pass
            return 'Apple Silicon'
        if platform.system() == 'Windows':
            proc_id = os.environ.get('PROCESSOR_IDENTIFIER')
            if proc_id:
                return proc_id.split(',')[0].strip()
        proc = platform.processor()
        if proc and proc.lower() not in ('', 'arm', 'i386', 'x86_64', 'amd64'):
            return proc.split(',')[0].strip()
        return platform.machine() or 'Host CPU'

    @staticmethod
    def get_deep_learning_device() -> torch.device:
        pref = settings.ACCELERATOR_DEVICE.lower()
        if pref == 'cpu':
            return torch.device('cpu')
        if pref == 'cuda' and torch.cuda.is_available():
            return torch.device('cuda')
        if pref == 'mps' and hasattr(torch.backends, 'mps') and torch.backends.mps.is_available() and torch.backends.mps.is_built():
            return torch.device('mps')
        if hasattr(torch.backends, 'mps') and torch.backends.mps.is_available() and torch.backends.mps.is_built():
            return torch.device('mps')
        if torch.cuda.is_available():
            return torch.device('cuda')
        return torch.device('cpu')

    @classmethod
    def get_hardware_info(cls) -> Dict[str, Any]:
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage(str(settings.STORAGE_ROOT.resolve()))
        mps_available = torch.backends.mps.is_available() if hasattr(torch.backends, 'mps') else False
        mps_built = torch.backends.mps.is_built() if hasattr(torch.backends, 'mps') else False
        cuda_available = torch.cuda.is_available()
        active_device = cls.get_deep_learning_device()
        clean_proc = cls.get_clean_processor_name()
        
        device_name = 'Host CPU'
        if active_device.type == 'mps':
            device_name = 'Apple Silicon GPU (MPS)'
        elif active_device.type == 'cuda':
            cuda_dev_name = torch.cuda.get_device_name(0) if cuda_available else 'CUDA'
            device_name = f'NVIDIA CUDA ({cuda_dev_name})'
        else:
            device_name = f'Host CPU ({clean_proc})'

        return {
            'platform': platform.platform(),
            'machine': platform.machine(),
            'processor': clean_proc,
            'cpu_count_physical': psutil.cpu_count(logical=False) or 4,
            'cpu_count_logical': psutil.cpu_count(logical=True) or 8,
            'cpu_percent': psutil.cpu_percent(interval=None),
            'ram': {
                'total_gb': round(mem.total / 1024 ** 3, 2),
                'available_gb': round(mem.available / 1024 ** 3, 2),
                'used_gb': round(mem.used / 1024 ** 3, 2),
                'percent': mem.percent,
                'is_near_capacity': mem.percent > settings.MAX_RAM_PERCENT
            },
            'disk': {
                'total_gb': round(disk.total / 1024 ** 3, 2),
                'free_gb': round(disk.free / 1024 ** 3, 2),
                'used_gb': round(disk.used / 1024 ** 3, 2),
                'percent': disk.percent,
                'has_sufficient_space': disk.free / 1024 ** 3 >= settings.MIN_FREE_DISK_GB
            },
            'deep_learning': {
                'framework': 'PyTorch',
                'framework_version': torch.__version__,
                'mps_available': mps_available,
                'mps_built': mps_built,
                'cuda_available': cuda_available,
                'active_device': str(active_device),
                'device_name': device_name
            }
        }

    @classmethod
    def check_resources_for_job(cls, estimated_ram_gb: float=1.0, estimated_disk_gb: float=0.5) -> Tuple[bool, str]:
        info = cls.get_hardware_info()
        available_ram = info['ram']['available_gb']
        free_disk = info['disk']['free_gb']
        if available_ram < estimated_ram_gb or info['ram']['percent'] > settings.MAX_RAM_PERCENT:
            msg = f"Insufficient RAM: {available_ram:.2f} GB available (requires {estimated_ram_gb:.2f} GB, current load {info['ram']['percent']}%)."
            logger.warning(msg)
            return (False, msg)
        if free_disk < estimated_disk_gb + settings.MIN_FREE_DISK_GB:
            msg = f'Insufficient Disk: {free_disk:.2f} GB free (requires {estimated_disk_gb:.2f} GB + {settings.MIN_FREE_DISK_GB:.2f} GB safety reserve).'
            logger.warning(msg)
            return (False, msg)
        return (True, 'Resources verified')

    @classmethod
    def ensure_resources_for_job(cls, estimated_ram_gb: float=1.0, estimated_disk_gb: float=0.5):
        ok, reason = cls.check_resources_for_job(estimated_ram_gb, estimated_disk_gb)
        if not ok:
            raise ResourceLimitExceededException(message=f'System resource governor rejected task: {reason}', details={'reason': reason})

    @classmethod
    def cleanup_accelerator_memory(cls):
        device = cls.get_deep_learning_device()
        if device.type == 'mps' and hasattr(torch, 'mps'):
            try:
                torch.mps.empty_cache()
                logger.debug('MPS cache cleared.')
            except Exception as e:
                logger.warning(f'Error clearing MPS cache: {e}')
        elif device.type == 'cuda' and torch.cuda.is_available():
            try:
                torch.cuda.empty_cache()
            except Exception as e:
                logger.warning(f'Error clearing CUDA cache: {e}')
