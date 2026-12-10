import logging
import sys
from pathlib import Path
from backend.app.config import settings

def setup_logging():
    log_dir: Path = settings.logs_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / 'nids.log'
    log_format = '%(asctime)s [%(levelname)s] [%(name)s] [%(process)d]: %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    handlers = [logging.StreamHandler(sys.stdout), logging.FileHandler(log_file, encoding='utf-8')]
    logging.basicConfig(level=logging.DEBUG if settings.DEBUG else logging.INFO, format=log_format, datefmt=date_format, handlers=handlers, force=True)
    logging.getLogger('uvicorn.access').setLevel(logging.INFO)
    logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO if settings.DEBUG else logging.WARNING)
    logging.getLogger('asyncpg').setLevel(logging.WARNING)
    logger = logging.getLogger('enhanced_nids')
    logger.info('Structured logging initialized. Log target: %s', log_file)
    return logger
logger = logging.getLogger('enhanced_nids')
