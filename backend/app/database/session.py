from typing import AsyncGenerator
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from backend.app.config import settings
from backend.app.logging_config import logger
async_engine = create_async_engine(settings.DATABASE_URL, echo=False, poolclass=NullPool)
AsyncSessionLocal = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False)
sync_engine = create_engine(settings.DATABASE_SYNC_URL, pool_pre_ping=True)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def check_db_connection() -> bool:
    try:
        async with async_engine.connect() as conn:
            result = await conn.execute(text('SELECT 1'))
            return result.scalar() == 1
    except Exception as e:
        logger.error(f'PostgreSQL connection check failed: {e}')
        return False
