import asyncio
import logging
from typing import Optional

from src.database.db_connection import db_conn
from src.modules.bots.handler.handler_user_message import UserMessageHandler, default_process_callback

_bot_handlers: dict[str, UserMessageHandler] = {}
_bot_handlers_lock: Optional[asyncio.Lock] = None

def _ensure_bot_handlers_lock():
    global _bot_handlers_lock
    if _bot_handlers_lock is None:
        _bot_handlers_lock = asyncio.Lock()

    return _bot_handlers_lock


async def get_bot_handler(
    business_id: str, 
    access_token: str, 
    channel: str, 
    manager = None,
    customer_name: Optional[str] = None,
    phone_number_id: Optional[str] = None, 
    agent_name: Optional[str] = None
) -> UserMessageHandler:
    """Универсальная функция: создаёт один экземпляр UserMessageHandler на agent_id,
    безопасна для конкурентного доступа (использует lock).
    При повторном вызове возвращает уже созданный handler.
    """
    result = await db_conn.execute_query("""
        SELECT agent_id
        FROM bots.agent_configs
        WHERE business_id = $1
    """, params = (business_id,))

    agent_id = result[0].get('agent_id')

    if agent_id in _bot_handlers:
        return _bot_handlers[agent_id]
    
    lock = _ensure_bot_handlers_lock()
    async with lock:
        if agent_id in _bot_handlers:
            return _bot_handlers[agent_id]
        
        handler = UserMessageHandler(
            agent_id, 
            process_callback=default_process_callback, 
            access_token=access_token, 
            channel=channel,
            manager=manager,
            customer_name=customer_name,
            phone_number_id=phone_number_id,
            agent_name=agent_name
        )
        await handler.start()    
        _bot_handlers[agent_id] = handler

        return handler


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
