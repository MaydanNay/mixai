import httpx
import asyncio
import logging
from fastapi import FastAPI
from contextlib import asynccontextmanager

from src.database.db_connection import db_conn
from src.server.initializers.init_db import init_db
from src.server.initializers.init_routes import init_routes
from src.server.initializers.init_first_bot_id import add_bot
from src.routers.private.init_crm import run_bot_crm_process
from src.modules.connections.telegram.telegram_bot import telegram_bot

from fastapi import Request

def get_http_client(request: Request) -> httpx.AsyncClient:
    if not hasattr(request.app.state, "http_client"):
        raise RuntimeError("HTTP client not initialized")
    return request.app.state.http_client

@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await db_conn.init_db_pool()
    logging.debug("Пул БД инициализирован и будет использоваться на протяжении всей работы приложения.")

    await init_db()

    # Получение конфигурации бота и CRM
    bot_id, crm, crm_username, crm_password = await add_bot()
    
    # Инициализация маршрутов FastAPI
    await init_routes(app)

    # Создаем клиент с таймаутом 30 секунд
    app.state.http_client = httpx.AsyncClient(timeout=30.0)
    logging.info("HTTP-клиент инициализирован с таймаутом 30 секунд.")
    
    # Запуск фоновых процессов с сохранением ссылок на задачи
    task_crm = asyncio.create_task(run_bot_crm_process(bot_id, crm, crm_username, crm_password))
    task_ai = asyncio.create_task(telegram_bot(bot_id))
    
    try:
        yield
    finally:
        # Закрываем клиент при завершении работы приложения
        await app.state.http_client.aclose()
        logging.info("HTTP-клиент закрыт.")

        logging.debug("Начало graceful shutdown: отмена фоновых задач и закрытие пула БД.")
        for task in (task_crm, task_ai):
            task.cancel()

        # Дожидаемся завершения задач с подавлением исключений (если задачи были отменены)
        await asyncio.gather(task_crm, task_ai, return_exceptions=True)

        # Закрытие пула БД
        await pool.close()
        logging.debug("Пул БД закрыт. Завершение работы сервера.")
