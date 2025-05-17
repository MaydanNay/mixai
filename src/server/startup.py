import asyncio
import logging
from fastapi import FastAPI
from contextlib import asynccontextmanager

from src.server.http_client import client 
from src.database.db_connection import db_conn
from src.server.initializers.init_db import init_db
from src.server.initializers.init_routes import init_routes
from src.routers.private.init_crm import run_bot_crm_process
from src.server.initializers.init_first_agent_id import add_bot
from src.modules.auth.telegram.telegram_bot import telegram_bot

# Новые импорты: sub-apps агентов
from src.modules.bots.assistant.agent_server import assistant
from src.modules.bots.foryouflowers.agent_server import consultant
from src.modules.bots.сhernika.agent_server import consultant_2
from src.modules.bots.auto_lider.agent_server import consultant_3

@asynccontextmanager
async def lifespan(app: FastAPI):
    pool_db = await db_conn.init_db_pool()
    logging.debug("Пул БД инициализирован и будет использоваться на протяжении всей работы приложения.")

    await init_db()

    # Получение конфигурации бота и CRM
    agent_id, crm, crm_username, crm_password = await add_bot()
    
    # Инициализация маршрутов FastAPI
    await init_routes(app)

    # Монтируем A2A-агентов на нужные префиксы
    app.mount("/a2a/foryouflowers", consultant.app, name="foryouflowers")
    app.mount("/a2a/сhernika", consultant_2.app, name="сhernika")
    app.mount("/a2a/burbon", consultant_3.app, name="burbon")
    app.mount("/a2a/maydan", assistant.app, name="maydan")

    # Создаем клиент с таймаутом 30 секунд
    pool_http = app.state.http_client = client
    logging.info("HTTP-клиент инициализирован.")
    

    # Запуск фоновых процессов с сохранением ссылок на задачи
    task_crm = asyncio.create_task(run_bot_crm_process(agent_id, crm, crm_username, crm_password))
    # task_ai = asyncio.create_task(telegram_bot(agent_id))
    
    try:
        yield
    finally:
        # Закрываем клиент при завершении работы приложения
        await pool_http.aclose()
        logging.info("HTTP-клиент закрыт.")

        logging.debug("Начало graceful shutdown: отмена фоновых задач и закрытие пула БД.")
        for task in (task_crm):
            task.cancel()

        # Дожидаемся завершения задач с подавлением исключений (если задачи были отменены)
        await asyncio.gather(task_crm, return_exceptions=True)

        # Закрытие пула БД
        await pool_db.close()
        logging.debug("Пул БД закрыт. Завершение работы сервера.")
