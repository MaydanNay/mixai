# database.py
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from fastapi import Depends
from typing import AsyncGenerator

DATABASE_URL = (
    f"postgresql+asyncpg://"
    f"{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
    f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/"
    f"{os.getenv('DB_NAME')}"
)

# 1) Асинхронный движок
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    future=True
)

# 2) Фабрика сессий
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession
)

Base = declarative_base()

# 3) Зависимость для FastAPI
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Выдаёт AsyncSession на каждый запрос; после завершения автоматически закрывается.
    """
    async with AsyncSessionLocal() as session:
        yield session
