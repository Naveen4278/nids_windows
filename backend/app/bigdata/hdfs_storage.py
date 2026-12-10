import os
import gzip
import json
import time
import uuid
import tarfile
import hashlib
import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pyarrow.fs as pafs
from backend.app.bigdata.config import bigdata_config
from backend.app.logging_config import logger

class HDFSDataLakeManager:

    def __init__(self, root_dir: Optional[Path]=None):
        self.root_dir = root_dir or bigdata_config.HDFS_ROOT_DIR
        self.raw_dir = self.root_dir / 'raw'
        self.processed_dir = self.root_dir / 'processed'
        self.archive_dir = self.root_dir / 'archive'
        self._fs = pafs.LocalFileSystem()
        self._initialize_tiers()

    def _initialize_tiers(self) -> None:
        for d in [self.raw_dir, self.processed_dir, self.archive_dir]:
            d.mkdir(parents=True, exist_ok=True)

    def write_raw_events(self, events: List[Dict[str, Any]]) -> str:
        if not events:
            return ''
        now = datetime.datetime.utcnow()
        hour_dir = self.raw_dir / now.strftime('%Y/%m/%d/%H')
        hour_dir.mkdir(parents=True, exist_ok=True)
        batch_id = uuid.uuid4().hex[:8]
        file_path = hour_dir / f"flows_{now.strftime('%M%S')}_{batch_id}.jsonl.gz"
        with gzip.open(file_path, 'wt', encoding='utf-8') as gz_file:
            for ev in events:
                gz_file.write(json.dumps(ev) + '\n')
        logger.debug(f'HDFS Raw Tier: Wrote {len(events)} events to {file_path}')
        return str(file_path)

    def write_processed_events(self, df: pd.DataFrame, partition_date: Optional[str]=None) -> str:
        if df.empty:
            return ''
        now = datetime.datetime.utcnow()
        date_str = partition_date or now.strftime('%Y/%m/%d')
        target_dir = self.processed_dir / date_str
        target_dir.mkdir(parents=True, exist_ok=True)
        batch_id = uuid.uuid4().hex[:8]
        file_path = target_dir / f"part_{now.strftime('%H%M%S')}_{batch_id}.parquet"
        clean_df = df.copy()
        for col in clean_df.columns:
            if clean_df[col].dtype == 'object':
                clean_df[col] = clean_df[col].apply(lambda v: json.dumps(v) if isinstance(v, (dict, list)) else str(v) if pd.notnull(v) else '')
        table = pa.Table.from_pandas(clean_df)
        pq.write_table(table, file_path, compression=bigdata_config.HDFS_PARQUET_COMPRESSION, use_dictionary=True)
        logger.debug(f'HDFS Processed Tier: Wrote {len(clean_df)} records to {file_path}')
        return str(file_path)

    def read_processed_events(self, limit: int=100) -> pd.DataFrame:
        parquet_files = sorted(self.processed_dir.glob('**/*.parquet'), reverse=True)
        if not parquet_files:
            return pd.DataFrame()
        dfs = []
        collected = 0
        for pf in parquet_files:
            try:
                table = pq.read_table(pf)
                pdf = table.to_pandas()
                dfs.append(pdf)
                collected += len(pdf)
                if collected >= limit:
                    break
            except Exception as e:
                logger.warning(f'Error reading Parquet file {pf}: {e}')
        if not dfs:
            return pd.DataFrame()
        combined = pd.concat(dfs, ignore_index=True)
        return combined.head(limit)

    def compact_to_archive(self, retention_days: int=30) -> Dict[str, Any]:
        now = datetime.datetime.utcnow()
        archive_month_dir = self.archive_dir / now.strftime('%Y/%m')
        archive_month_dir.mkdir(parents=True, exist_ok=True)
        archive_filename = f"nids_audit_archive_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.tar.gz"
        archive_path = archive_month_dir / archive_filename
        files_to_archive = list(self.processed_dir.glob('**/*.parquet'))[:50]
        if not files_to_archive:
            return {'status': 'no_files_to_archive', 'archive_path': None, 'files_archived_count': 0, 'sha256': None}
        with tarfile.open(archive_path, 'w:gz') as tar:
            for f in files_to_archive:
                tar.add(f, arcname=f.relative_to(self.root_dir))
        hasher = hashlib.sha256()
        with open(archive_path, 'rb') as f:
            while (chunk := f.read(65536)):
                hasher.update(chunk)
        sha256_hash = hasher.hexdigest()
        return {'status': 'success', 'archive_path': str(archive_path), 'files_archived_count': len(files_to_archive), 'archive_size_bytes': archive_path.stat().st_size, 'sha256': sha256_hash, 'created_at': now.isoformat()}

    def _get_dir_size_bytes(self, path: Path) -> int:
        total = 0
        if not path.exists():
            return 0
        for entry in os.scandir(path):
            if entry.is_file(follow_symlinks=False):
                total += entry.stat().st_size
            elif entry.is_dir(follow_symlinks=False):
                total += self._get_dir_size_bytes(Path(entry.path))
        return total

    def get_lake_stats(self) -> Dict[str, Any]:
        raw_size = self._get_dir_size_bytes(self.raw_dir)
        proc_size = self._get_dir_size_bytes(self.processed_dir)
        arch_size = self._get_dir_size_bytes(self.archive_dir)
        total_size = raw_size + proc_size + arch_size
        raw_files = len(list(self.raw_dir.glob('**/*.jsonl.gz')))
        proc_files = len(list(self.processed_dir.glob('**/*.parquet')))
        arch_files = len(list(self.archive_dir.glob('**/*.tar.gz')))
        max_quota_gb = bigdata_config.HDFS_MAX_LAKE_SIZE_GB
        total_gb = total_size / 1024 ** 3
        return {'root_path': str(self.root_dir.resolve()), 'storage_type': 'HDFS-Compatible PyArrow Data Lake', 'execution_mode': 'local_arm64', 'total_size_mb': round(total_size / 1024 ** 2, 2), 'total_size_gb': round(total_gb, 4), 'max_quota_gb': max_quota_gb, 'quota_usage_percent': round(total_gb / max_quota_gb * 100, 2) if max_quota_gb > 0 else 0.0, 'tiers': {'raw': {'path': str(self.raw_dir), 'file_count': raw_files, 'size_mb': round(raw_size / 1024 ** 2, 2), 'format': 'JSONL.gz'}, 'processed': {'path': str(self.processed_dir), 'file_count': proc_files, 'size_mb': round(proc_size / 1024 ** 2, 2), 'format': 'Columnar Parquet (Snappy)'}, 'archive': {'path': str(self.archive_dir), 'file_count': arch_files, 'size_mb': round(arch_size / 1024 ** 2, 2), 'format': 'Tar.gz + SHA256'}}}
hdfs_lake_manager = HDFSDataLakeManager()
