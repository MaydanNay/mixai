import logging
import asyncio
from fastapi import FastAPI
from contextlib import asynccontextmanager
from fastapi.staticfiles import StaticFiles

from src.server.initializers.init_db import init_db
from src.modules.bot.poll_new_bots import poll_new_bots
from src.server.initializers.init_routes import init_routes
from src.server.initializers.init_first_bot_id import add_bot

@asynccontextmanager
async def startup(app: FastAPI):
    """
    Контекстный менеджер для инициализации приложения FastAPI.
    """
    await add_bot()
    await init_db()
    await init_routes(app)

    # Основная инициализация: статические файлы
    # app.mount("/public", StaticFiles(directory="src/modules/common/public"), name="public")

    app.mount("/uploads", StaticFiles(directory=".uploads"), name="uploads")
    app.mount("/uploads_manager", StaticFiles(directory=".uploads_manager"), name="uploads_manager")


    # Запускаем фоновую задачу для опроса новых клиентов
    asyncio.create_task(poll_new_bots(interval=30))
    
    yield
    logging.debug("Сервер останавливается.")
