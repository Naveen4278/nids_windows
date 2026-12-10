from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.config import settings
from backend.app.logging_config import setup_logging
from backend.app.exceptions import NIDSException, nids_exception_handler, generic_exception_handler
from backend.app.core.storage import StorageManager
from backend.app.core.hardware import HardwareGovernor
from backend.app.core.rate_limiter import SecurityHeadersAndRateLimitMiddleware
from backend.app.api.v1.router import api_router
from backend.app.api.v1.endpoints.health import get_system_health
logger = setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f'Starting {settings.APP_NAME} v{settings.APP_VERSION} ({settings.ENV})')
    StorageManager.initialize_storage()
    device = HardwareGovernor.get_deep_learning_device()
    logger.info(f'PyTorch Deep Learning Engine initialized. Accelerator device: {device}')
    from backend.app.ml.streaming_engine import StreamingIntrusionEngine
    streaming_engine = StreamingIntrusionEngine.get_instance()
    streaming_engine.start_consumer()
    yield
    logger.info(f'Shutting down {settings.APP_NAME}')
    streaming_engine.stop_simulation()
    streaming_engine.stop_consumer()
    HardwareGovernor.cleanup_accelerator_memory()
app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, description='Enhanced Network Intrusion Detection System with PyTorch Hardware Acceleration', docs_url='/docs', redoc_url='/redoc', openapi_url='/openapi.json', lifespan=lifespan)
app.add_middleware(SecurityHeadersAndRateLimitMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
app.add_exception_handler(NIDSException, nids_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)
app.add_api_route('/api/health', get_system_health, methods=['GET'], tags=['Health Check'])
app.add_api_route('/health', get_system_health, methods=['GET'], tags=['Health Check'])
app.include_router(api_router, prefix='/api/v1')

@app.get('/', tags=['Root'])
async def root():
    return {'app': settings.APP_NAME, 'version': settings.APP_VERSION, 'status': 'online', 'docs': '/docs', 'health': '/api/health', 'hardware_accelerator': str(HardwareGovernor.get_deep_learning_device())}
