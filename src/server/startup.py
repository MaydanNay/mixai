import asyncio
import logging
from fastapi import FastAPI
from contextlib import asynccontextmanager
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from src.server.http_client import client 
from src.database.db_connection import db_conn
from src.server.initializers.init_db import init_db
from src.server.initializers.init_routes import init_routes
from src.routers.private.init_crm import run_bot_crm_process
from src.server.initializers.init_first_agent_id import add_bot
from src.modules.auth.telegram.telegram_bot import telegram_bot
from src.server.initializers.init_whatsapp import init_wa_sessions
from src.modules.bots.handler.handler_bot import _periodic_cleanup_task
from src.modules.auth.waba.auth_waba.waba_refresh_token import refresh_whatsapp_tokens_periodically

# sub-apps агентов
from src.modules.bots.assistant.agent_server import assistant
from src.modules.bots.foryouflowers.agent_server import consultant

# Инициализация планировщика
scheduler = AsyncIOScheduler()

async def periodic_token_refresh():
    records = await db_conn.execute_query("""
        SELECT waba_id, agent_id 
        FROM services.waba
        WHERE waba_expires_at < NOW() + INTERVAL '15 days'
    """)
    for rec in records:
        waba_id, agent_id = rec
        await refresh_whatsapp_tokens_periodically(waba_id, agent_id)

# Добавляем задачу в планировщик (обновление раз в день)
scheduler.add_job(periodic_token_refresh, IntervalTrigger(days=1))

@asynccontextmanager
async def lifespan(app: FastAPI):
    pool_db = await db_conn.init_db_pool()

    await init_db()

    # Получение конфигурации бота и CRM
    agent_id, crm, crm_username, crm_password = await add_bot()
    
    # Инициализация маршрутов FastAPI
    await init_routes(app)

    # Монтируем A2A-агентов на нужные префиксы
    app.mount("/a2a/foryouflowers", consultant.app, name="foryouflowers")
    app.mount("/a2a/maydan", assistant.app, name="maydan")

    # Создаем клиент с таймаутом 30 секунд
    pool_http = app.state.http_client = client
    logging.info("HTTP-клиент инициализирован.")


    # Запуск фоновых процессов с сохранением ссылок на задачи
    handler_cleanup_task = asyncio.create_task(_periodic_cleanup_task(interval_seconds=600))
    # task_crm = asyncio.create_task(run_bot_crm_process(agent_id, crm, crm_username, crm_password))
    # task_ai = asyncio.create_task(telegram_bot(agent_id))
    
    asyncio.create_task(init_wa_sessions(db_conn))

    # Соберём список background tasks в app.state чтобы управлять ими при shutdown
    app.state.background_tasks = {
        "handler_cleanup_task": handler_cleanup_task,
        # "task_crm": task_crm,
    }

    try:
        # Вызов обновления токенов сразу при старте
        await periodic_token_refresh()

        # Инициализируем сессии WhatsApp
        # await init_wa_sessions(db_conn)

        # Запускаем планировщик при старте приложения
        scheduler.start()

        yield
        
    finally:
        try:
            scheduler.shutdown()
        except AttributeError:
           logging.warning("Scheduler already shut down or loop missing")
           pass

        # Закрываем клиент при завершении работы приложения
        await pool_http.aclose()
        logging.info("HTTP-клиент закрыт.")

        # cancel background tasks
        bg = getattr(app.state, "background_tasks", {})
        if bg:
            for name, task in bg.items():
                try:
                    task.cancel()
                except Exception:
                    logging.exception(f"Failed to cancel task {name}")

            # Дожидаемся завершения задач
            await asyncio.gather(*bg.values(), return_exceptions=True)
            logging.info("Background tasks cancelled and awaited.")

        # Закрытие пула БД
        await pool_db.close()
        logging.debug("Пул БД закрыт. Завершение работы сервера.")
