from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_NAME: str = 'Enhanced NIDS'
    APP_VERSION: str = '1.0.0'
    ENV: str = 'development'
    DEBUG: bool = True
    HOST: str = '0.0.0.0'
    PORT: int = 8080
    DATABASE_URL: str = 'postgresql+asyncpg://rajasurendra@localhost:5432/nids_db'
    DATABASE_SYNC_URL: str = 'postgresql+psycopg2://rajasurendra@localhost:5432/nids_db'
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    STORAGE_ROOT: Path = BASE_DIR / 'data'
    MAX_STORAGE_GB: float = 20.0
    MIN_FREE_DISK_GB: float = 0.2
    MAX_RAM_PERCENT: float = 88.0
    RAM_SOFT_LIMIT_GB: float = 12.0
    MAX_CONCURRENT_TRAINING_JOBS: int = 2
    MAX_DATAFRAME_MEMORY_MB: int = 2048
    DEEP_LEARNING_FRAMEWORK: str = 'pytorch'
    ACCELERATOR_DEVICE: str = 'auto'
    MPS_CACHE_CLEARANCE: str = 'enabled'
    CONFIDENCE_THRESHOLD: float = 0.9
    RETENTION_DAYS: int = 60
    JWT_SECRET_KEY: str = 'enhanced_nids_secure_jwt_secret_key_2026_m2_silicon'
    JWT_ALGORITHM: str = 'HS256'
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    MAX_UPLOAD_SIZE_MB: float = 100.0
    RATE_LIMIT_PER_MINUTE: int = 120
    LOGIN_RATE_LIMIT_PER_MINUTE: int = 10
    CORS_ORIGINS: List[str] = ['http://localhost:3000', 'http://127.0.0.1:3000', 'http://localhost:8000', 'http://127.0.0.1:8000']
    model_config = SettingsConfigDict(env_file=str(Path(__file__).resolve().parent.parent.parent / '.env'), env_file_encoding='utf-8', extra='ignore')

    @property
    def raw_data_dir(self) -> Path:
        return self.STORAGE_ROOT / 'raw'

    @property
    def processed_data_dir(self) -> Path:
        return self.STORAGE_ROOT / 'processed'

    @property
    def models_dir(self) -> Path:
        return self.STORAGE_ROOT / 'models'

    @property
    def checkpoints_dir(self) -> Path:
        return self.STORAGE_ROOT / 'checkpoints'

    @property
    def reports_dir(self) -> Path:
        return self.STORAGE_ROOT / 'reports'

    @property
    def logs_dir(self) -> Path:
        return self.STORAGE_ROOT / 'logs'
settings = Settings()
