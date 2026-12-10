from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel
from backend.app.config import settings

class BigDataConfig(BaseModel):
    STREAMING_BACKEND: str = 'local'
    STREAMING_PROCESSOR: str = 'local'
    KAFKA_BOOTSTRAP_SERVERS: str = 'localhost:9092'
    KAFKA_CLIENT_ID: str = 'enhanced-nids-agent'
    KAFKA_RAW_TOPIC: str = 'nids.events.raw'
    KAFKA_PROCESSED_TOPIC: str = 'nids.events.processed'
    KAFKA_ALERTS_TOPIC: str = 'nids.alerts'
    KAFKA_DLQ_TOPIC: str = 'nids.events.dlq'
    KAFKA_CONSUMER_GROUP: str = 'nids-stream-processors'
    KAFKA_RETRY_BACKOFF_MS: int = 500
    KAFKA_MAX_RETRIES: int = 3
    KAFKA_ENABLED: bool = False
    SPARK_APP_NAME: str = 'EnhancedNIDS-SparkStreaming'
    SPARK_MASTER: str = 'local[*]'
    SPARK_MICRO_BATCH_WINDOW_SEC: int = 5
    SPARK_WATERMARK_DELAY_MIN: int = 10
    SPARK_CHECKPOINT_DIR: Path = settings.checkpoints_dir / 'spark'
    HDFS_ENABLED: bool = True
    HDFS_ROOT_DIR: Path = settings.STORAGE_ROOT / 'hdfs'
    HDFS_RAW_DIR: Path = settings.STORAGE_ROOT / 'hdfs' / 'raw'
    HDFS_PROCESSED_DIR: Path = settings.STORAGE_ROOT / 'hdfs' / 'processed'
    HDFS_ARCHIVE_DIR: Path = settings.STORAGE_ROOT / 'hdfs' / 'archive'
    HDFS_PARQUET_COMPRESSION: str = 'snappy'
    HDFS_MAX_LAKE_SIZE_GB: float = 10.0
bigdata_config = BigDataConfig()
