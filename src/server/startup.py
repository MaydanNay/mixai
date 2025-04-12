import logging
import asyncio
from fastapi import FastAPI
from contextlib import asynccontextmanager

from src.server.initializers.init_db import init_db
from src.server.initializers.init_routes import init_routes
from src.server.initializers.init_first_bot_id import add_bot
from src.routers.private.init_crm import run_bot_crm_process
from src.modules.connections.telegram.telegram_bot import AI_manager

# Контекстный менеджер для инициализации приложения FastAPI
@asynccontextmanager
async def startup(app: FastAPI):
    await init_db()
    bot_id, crm, crm_username, crm_password = await add_bot()
    await init_routes(app)
    asyncio.create_task(run_bot_crm_process(bot_id, crm, crm_username, crm_password))
    asyncio.create_task(AI_manager(bot_id))

    yield
    logging.debug("Сервер останавливается.")
