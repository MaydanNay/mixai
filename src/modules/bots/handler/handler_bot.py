import json
import logging
import asyncio
from uuid import UUID
from typing import Optional

from src.database.db_connection import db_conn
from src.modules.bots.handler.handler_user_message import UserMessageHandler, default_process_callback

_bot_handlers: dict[str, UserMessageHandler] = {}
_bot_handlers_lock: Optional[asyncio.Lock] = None

def _ensure_bot_handlers_lock() -> asyncio.Lock:
    global _bot_handlers_lock
    if _bot_handlers_lock is None:
        _bot_handlers_lock = asyncio.Lock()

    return _bot_handlers_lock


async def get_bot_handler(
    business_id: str | UUID,
    business_name: str,
    access_token: str, 
    channel: str, 
    manager: object = None,
    thread_id: str | UUID = None,
    customer_name: Optional[str] = None,
    phone_number_id: Optional[str] = None,
    
    agent_id: Optional[str | UUID] = None,
    agent_name: Optional[str] = None,
    test_mode: bool = False
) -> UserMessageHandler:
    """Универсальная функция: выбирает AI-агента по каналу связи 
    и создаёт один безопасный для конкурентного доступа экземпляр UserMessageHandler на agent_id.
    При повторном вызове возвращает уже созданный handler.
    """
    if channel != "ws":
        try:
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name
                FROM bots.agent_configs
                WHERE business_id = $1 
                    AND agent_active = TRUE 
                    AND agent_channels @> $2::jsonb
                LIMIT 1
            """, params = (business_id, json.dumps([channel])), fetch=True)
            if not rows:
                logging.info("Нет активных AI-агентов для business = %s с channel = %s", business_id, channel)
                return None
            
            agent_id = rows[0].get('agent_id')
            agent_name = rows[0].get('agent_name')
            logging.info(f"\n=== [get_bot_handler] {agent_name}: {agent_id} ===\n")
            if not agent_id:
                logging.warning("Query returned empty agent_id for business = %s channel = %s", business_id, channel)
                return None
        except Exception:
            logging.exception("Error while selecting agent for business = %s channel = %s", business_id, channel)
            return None

    # Если уже есть handler - вернуть его
    if agent_id in _bot_handlers:
        return _bot_handlers[agent_id]
    
    # Создаём новый handler под lock
    lock = _ensure_bot_handlers_lock()
    async with lock:
        if agent_id in _bot_handlers:
            return _bot_handlers[agent_id]
        
        try:
            handler = UserMessageHandler(
                business_id = business_id,
                business_name = business_name,
                agent_id = agent_id,
                agent_name = agent_name,
                access_token = access_token, 
                channel = channel,
                manager = manager,
                customer_name = customer_name,
                phone_number_id = phone_number_id,
                process_callback = default_process_callback,
                test_mode = test_mode,
            )
            await handler.start()    
            _bot_handlers[agent_id] = handler

            return handler
        except Exception:
            logging.exception("Failed to create/start handler for agent %s", agent_id)
            return None


async def cleanup_bot_handlers():
    """Удаляем неактивные обработчики из памяти и корректно их останавливаем.
    Сначала собираем список кандидатов под lock, затем останавливаем их вне lock.
    """
    to_remove = []
    lock = _ensure_bot_handlers_lock()
    async with lock:
        for aid, handler in list(_bot_handlers.items()):
            try:
                if handler is None:
                    _bot_handlers.pop(aid, None)
                    continue
                if not handler.is_active():
                    to_remove.append(aid)
            except Exception:
                _bot_handlers.pop(aid, None)

    # Остановим и удалим вне lock - чтобы не держать lock пока выполняется stop()
    for aid in to_remove:
        handler = _bot_handlers.get(aid)
        if not handler:
            continue
        try:
            await handler.stop()
        except Exception:
            logging.exception("Error stopping handler %s during cleanup", aid)
        async with lock:
            _bot_handlers.pop(aid, None)
        logging.info("Removed inactive handler %s", aid)


async def _periodic_cleanup_task(interval_seconds: int = 3600):
    try:
        while True:
            try:
                await cleanup_bot_handlers()
            except asyncio.CancelledError:
                logging.info("_periodic_cleanup_task cancelled, exiting.")
                raise
            except Exception:
                logging.exception("Error during cleanup_bot_handlers run")
            await asyncio.sleep(interval_seconds)
    except asyncio.CancelledError:
        return
