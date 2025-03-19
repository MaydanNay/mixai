import logging
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from create_bot import add_bot
from database._db_init import init_db
from web.manager_office.auth_manager.auth_manager import auth_router, auth_manager

from src.routers.router import router
from src.poll_new_bots import poll_new_bots

async def init_base():
    """
    Создает схемы, таблицы и добавляет первого bot_id в БД.
    """
    await init_db()
    await add_bot()

@asynccontextmanager
async def startup(app: FastAPI):
    """
    Контекстный менеджер для инициализации приложения FastAPI.
    """
    await init_base()

    # Подключаем роутер к приложению
    app.include_router(router)

    # await auth_manager(auth_router)
    # app.include_router(auth_router, prefix="/manager")

    # Основная инициализация
    app.mount("/public", StaticFiles(directory="web/shared/public"), name="public")
    
    # Инициализация для менеджерского кабинета:
    app.mount("/manager/public", StaticFiles(directory="web/manager_office"), name="manager_public")
    manager_templates = Jinja2Templates(directory="web/manager_office")

    # Инициализация для админского кабинета:
    app.mount("/admin/public", StaticFiles(directory="web/admin_office"), name="admin_public")
    admin_templates = Jinja2Templates(directory="web/admin_office")

    # Запускаем фоновую задачу для опроса новых клиентов
    asyncio.create_task(poll_new_bots(interval=30))
    
    yield
    logging.debug("Сервер останавливается.")