import logging
import asyncio
from fastapi import FastAPI
from contextlib import asynccontextmanager

from src.server.initializers.init_db import init_db
from src.server.initializers.init_routes import init_routes
from src.server.initializers.init_first_bot_id import add_bot

@asynccontextmanager
async def startup(app: FastAPI):
    """
    Контекстный менеджер для инициализации приложения FastAPI.
    """

    # Инициализация "старта"
    await init_db()
    await add_bot()
    await init_routes(app)

    yield
    logging.debug("Сервер останавливается.")
