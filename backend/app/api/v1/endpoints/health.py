import datetime
from fastapi import APIRouter
from backend.app.config import settings
from backend.app.core.hardware import HardwareGovernor
from backend.app.core.storage import StorageManager
from backend.app.database.session import check_db_connection
from backend.app.schemas.health import SystemHealthResponse
router = APIRouter()

@router.get('', response_model=SystemHealthResponse)
async def get_system_health():
    db_connected = await check_db_connection()
    hw_info = HardwareGovernor.get_hardware_info()
    storage_stats = StorageManager.get_storage_stats()
    is_healthy = db_connected and hw_info['disk']['has_sufficient_space']
    return SystemHealthResponse(status='healthy' if is_healthy else 'degraded', app_name=settings.APP_NAME, version=settings.APP_VERSION, environment=settings.ENV, timestamp=datetime.datetime.utcnow().isoformat(), database_connected=db_connected, hardware=hw_info, ram=hw_info['ram'], disk=hw_info['disk'], deep_learning=hw_info['deep_learning'], storage=storage_stats)
