import asyncio
import datetime
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from enum import Enum
from typing import Any, Callable, Dict, Optional
from backend.app.config import settings
from backend.app.core.hardware import HardwareGovernor
from backend.app.logging_config import logger

class JobStatus(str, Enum):
    QUEUED = 'queued'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'

class BackgroundJob:

    def __init__(self, job_id: str, name: str, job_type: str, payload: Optional[Dict[str, Any]]=None):
        self.id = job_id
        self.name = name
        self.job_type = job_type
        self.payload = payload or {}
        self.status = JobStatus.QUEUED
        self.progress: float = 0.0
        self.current_stage: str = 'Initialized'
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        self.created_at = datetime.datetime.utcnow()
        self.started_at: Optional[datetime.datetime] = None
        self.finished_at: Optional[datetime.datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return {'id': self.id, 'name': self.name, 'job_type': self.job_type, 'status': self.status.value, 'progress': round(self.progress, 1), 'current_stage': self.current_stage, 'result': self.result, 'error': self.error, 'created_at': self.created_at.isoformat() if self.created_at else None, 'started_at': self.started_at.isoformat() if self.started_at else None, 'finished_at': self.finished_at.isoformat() if self.finished_at else None, 'duration_seconds': round((self.finished_at - self.started_at).total_seconds(), 2) if self.finished_at and self.started_at else None}

class JobManager:
    _instance: Optional['JobManager'] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(JobManager, cls).__new__(cls)
            cls._instance.jobs: Dict[str, BackgroundJob] = {}
            cls._instance.executor = ThreadPoolExecutor(max_workers=settings.MAX_CONCURRENT_TRAINING_JOBS, thread_name_prefix='nids_worker')
            cls._instance.semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_TRAINING_JOBS)
        return cls._instance

    def create_job(self, name: str, job_type: str, payload: Optional[Dict[str, Any]]=None) -> BackgroundJob:
        job_id = str(uuid.uuid4())
        job = BackgroundJob(job_id=job_id, name=name, job_type=job_type, payload=payload)
        self.jobs[job_id] = job
        logger.info(f'Registered background job {job_id} ({name}, type={job_type})')
        return job

    def get_job(self, job_id: str) -> Optional[BackgroundJob]:
        return self.jobs.get(job_id)

    def list_jobs(self, limit: int=50) -> Dict[str, Any]:
        sorted_jobs = sorted(self.jobs.values(), key=lambda j: j.created_at, reverse=True)[:limit]
        return {'total': len(self.jobs), 'jobs': [j.to_dict() for j in sorted_jobs]}

    async def submit_task(self, job: BackgroundJob, fn: Callable[..., Any], *args, estimated_ram_gb: float=1.0, estimated_disk_gb: float=0.5, **kwargs):
        asyncio.create_task(self._execute_wrapper(job, fn, estimated_ram_gb, estimated_disk_gb, *args, **kwargs))

    async def _execute_wrapper(self, job: BackgroundJob, fn: Callable[..., Any], estimated_ram_gb: float, estimated_disk_gb: float, *args, **kwargs):
        async with self.semaphore:
            job.status = JobStatus.RUNNING
            job.started_at = datetime.datetime.utcnow()
            job.current_stage = 'Verifying system resources'
            logger.info(f'Starting job {job.id} - {job.name}')
            try:
                HardwareGovernor.ensure_resources_for_job(estimated_ram_gb, estimated_disk_gb)
                loop = asyncio.get_running_loop()
                import functools
                task_callable = functools.partial(fn, job, *args, **kwargs)
                result = await loop.run_in_executor(self.executor, task_callable)
                job.result = result if isinstance(result, dict) else {'output': str(result)}
                job.status = JobStatus.COMPLETED
                job.progress = 100.0
                job.current_stage = 'Completed successfully'
                logger.info(f'Job {job.id} completed successfully')
            except Exception as e:
                job.status = JobStatus.FAILED
                job.error = str(e)
                job.current_stage = f'Failed: {str(e)}'
                logger.error(f'Job {job.id} failed: {traceback.format_exc()}')
            finally:
                job.finished_at = datetime.datetime.utcnow()
                HardwareGovernor.cleanup_accelerator_memory()
job_manager = JobManager()
