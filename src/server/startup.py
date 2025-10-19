# src/server/startup.py

import os
import json
import glob
import asyncio
import logging
from pathlib import Path
from fastapi import FastAPI
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from qdrant_client import AsyncQdrantClient
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from src.server.http_client import client 
from src.database.db_connection import db_conn
from src.server.initializers.init_db import init_db
from src.modules.qdrant.utils import ensure_collection
from src.modules.qdrant.client import create_qdrant_client
from src.server.initializers.init_routes import init_routes
from src.routers.private.init_crm import run_bot_crm_process
from src.modules.base.utils.openai_client import OpenAIWrapper
from src.server.initializers.init_first_agent_id import add_bot
from src.modules.auth.telegram.telegram_bot import telegram_bot
from src.server.initializers.init_whatsapp import init_wa_sessions
from src.modules.bots.handler.handler_bot import _periodic_cleanup_task
from src.modules.qdrant.sparse_embedder_tfidf import TfidfSparseEmbedder
from src.modules.auth.waba.auth_waba.waba_refresh_token import refresh_whatsapp_tokens_periodically
from src.modules.clients.community_agents.tasks import start_global_dispatch_background_task, stop_global_dispatch_background_task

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
    # agent_id, crm, crm_username, crm_password = await add_bot()
    
    # Инициализация маршрутов
    await init_routes(app)

    # Монтируем A2A-агентов на нужные префиксы
    # app.mount("/a2a/foryouflowers", consultant.app, name="foryouflowers")
    # app.mount("/a2a/maydan", assistant.app, name="maydan")

    # Создаем клиент с таймаутом 30 секунд
    pool_http = app.state.http_client = client
    logging.info("HTTP-клиент инициализирован.")

    # Инициализируем, проверяем и создаем коллекцию Qdrant
    app.state.qdrant_client = await create_qdrant_client()

    # Инициализируем OpenAI 
    app.state.openai_wrapper = OpenAIWrapper(api_key=os.getenv("OPENAI_KEY"))

    # --- Sparse TF-IDF embedder init (load or fit if missing) ---
    tfidf_path = os.getenv("TFIDF_PERSIST_PATH", "/var/lib/mixai/tfidf.pkl")
    corpus_glob = os.getenv("TFIDF_CORPUS_GLOB", "/data/corpus/*.txt")
    tfidf_max_features = int(os.getenv("TFIDF_MAX_FEATURES", "50000"))
    tfidf_top_k = int(os.getenv("TFIDF_TOP_K", "64"))
    tfidf_force_fit = os.getenv("TFIDF_FORCE_FIT", "false").lower() in ("1", "true", "yes")

    # ensure parent dir exists
    try:
        parent_dir = Path(tfidf_path).parent
        parent_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        logging.exception("Failed to ensure TFIDF persist directory %s", parent_dir)

    emb = TfidfSparseEmbedder(
        persist_path = tfidf_path,
        max_features = tfidf_max_features,
        top_k = tfidf_top_k
    )

    # fast load attempt
    try:
        emb.load()
        logging.info("TF-IDF load attempted from %s -> fitted=%s", tfidf_path, emb.fitted)
    except Exception:
        logging.exception("Failed to load TF-IDF from %s (will try to fit if corpus available)", tfidf_path)

    # decide if we need to fit
    need_fit = (not emb.fitted) or tfidf_force_fit
    if need_fit:
        logging.info("TF-IDF fit required (fitted=%s, force=%s). Looking for corpus at: %s", emb.fitted, tfidf_force_fit, corpus_glob)
        try:
            files = glob.glob(corpus_glob)
            if not files:
                logging.warning("No corpus files found for TF-IDF fit (pattern=%s). Sparse will be disabled until model is available.", corpus_glob)
            else:
                texts = []
                for pth in files:
                    try:
                        with open(pth, "r", encoding="utf-8", errors="ignore") as fh:
                            texts.append(fh.read())
                    except Exception:
                        logging.exception("Failed to read corpus file %s (skip)", pth)

                if texts:
                    logging.info("Fitting TF-IDF on %d docs (this may take some time)...", len(texts))
                    loop = asyncio.get_running_loop()

                    # повторная попытка загрузки, чтобы избежать гонки
                    try:
                        emb.load()
                        if emb.fitted:
                            logging.info("TF-IDF became available while reading corpus — skipping fit.")
                            need_fit = False
                    except Exception:
                        logging.debug("Reload attempt before fit failed (continuing to fit)")

                    try:
                        # Run fit in threadpool (sklearn is CPU-bound)
                        await loop.run_in_executor(None, emb.fit, texts)
                        logging.info("TF-IDF fitted and persisted to %s", tfidf_path)
                        
                        # write meta
                        try:
                            meta = {
                                "fitted_at": datetime.now(timezone.utc).isoformat(),
                                "max_features": tfidf_max_features,
                                "top_k": tfidf_top_k,
                                "vocab_size": len(getattr(emb.vectorizer, "vocabulary_", {}) or {}),
                            }
                            meta_path = tfidf_path + ".meta"
                            with open(meta_path, "w", encoding="utf-8") as mh:
                                json.dump(meta, mh, ensure_ascii=False, indent=2)
                            logging.info("TF-IDF meta saved to %s", meta_path)
                        except Exception:
                            logging.exception("Failed to write TF-IDF meta file")
                    except Exception:
                        logging.exception("TF-IDF fit failed")
                else:
                    logging.warning("Corpus files were found but no texts could be read. Sparse disabled.")
        except Exception:
            logging.exception("Unexpected error during TF-IDF fit attempt")

    # attach embedder regardless of fitted state
    app.state.sparse_embedder = emb
    logging.info("Sparse embedder attached to app.state (fitted=%s, path=%s)", getattr(emb, "fitted", False), tfidf_path)

    # --- set global state for qdrant.client ---
    from src.modules.qdrant.client import set_global_state
    set_global_state(app.state)
    logging.info("Global state passed to qdrant.client: qdrant=%s openai=%s",
        bool(getattr(app.state, "qdrant_client", None)),
        bool(getattr(app.state, "openai_wrapper", None))
    )
    
    # Запуск фоновых процессов с сохранением ссылок на задачи
    handler_cleanup_task = asyncio.create_task(_periodic_cleanup_task(interval_seconds=600))
    # task_crm = asyncio.create_task(run_bot_crm_process(agent_id, crm, crm_username, crm_password))
    # task_ai = asyncio.create_task(telegram_bot(agent_id))
    
    # Соберём список background tasks в app.state
    app.state.background_tasks = {
        "handler_cleanup_task": handler_cleanup_task,
        # "task_crm": task_crm,
    }

    try:
        # Вызов обновления токенов сразу при старте
        await periodic_token_refresh()

        # Инициализируем сессии WhatsApp
        # asyncio.create_task(init_wa_sessions(db_conn))

        await start_global_dispatch_background_task()

        # Запускаем планировщик при старте приложения
        scheduler.start()

        yield
        
    finally:
        # Закрываем фоновую задачу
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

        try:
            scheduler.shutdown()
        except AttributeError:
           logging.warning("Scheduler already shut down or loop missing")
           pass

        # Закрываем клиент при завершении работы приложения
        await pool_http.aclose()
        logging.info("HTTP-клиент закрыт.")

        # Закрываем Qdrant
        qc = getattr(app.state, "qdrant_client", None)
        if qc:
            try:
                await qc.close()
            except Exception:
                logging.exception("Failed to close qdrant client")

        # Закрываем OpenAI wrapper если нужно (необязательно)
        ow = getattr(app.state, "openai_wrapper", None)
        if ow:
            try:
                app.state.openai_wrapper = None
            except Exception:
                logging.exception("Failed to cleanup OpenAI wrapper")

        # Закрытие пула БД
        await pool_db.close()
        logging.debug("Пул БД закрыт. Завершение работы сервера.")
