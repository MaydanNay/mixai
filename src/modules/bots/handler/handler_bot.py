import asyncio
from typing import Optional

from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

_bot_handlers: dict[str, UserMessageHandler] = {}
_bot_handlers_lock = asyncio.Lock()

async def get_bot_handler(
    agent_id: str, 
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
    # fast-path без lock (double-check) - уменьшает контенцию
    if agent_id in _bot_handlers:
        return _bot_handlers[agent_id]
    
    async with _bot_handlers_lock:
        # проверяем ещё раз внутри lock
        if agent_id in _bot_handlers:
            return _bot_handlers[agent_id]
        
        handler = UserMessageHandler(
            agent_id, 
            process_callback=process_callback, 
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
    """Удаляем неактивные обработчики из памяти.
    """
    async with _bot_handlers_lock:
        for aid in list(_bot_handlers.keys()):
            try:
                if not _bot_handlers[aid].is_active():
                    del _bot_handlers[aid]
            except Exception:
                del _bot_handlers[aid]

async def _periodic_cleanup_task(interval_seconds: int = 3600):
    while True:
        try:
            await cleanup_bot_handlers()
        except Exception:
            pass
        await asyncio.sleep(interval_seconds)




# Опция: запускать таск при старте приложения (можно оставить или запускать в событии startup)
try:
    asyncio.create_task(_periodic_cleanup_task())
except Exception:
    # в некоторых тест/импорт окружениях создание таска может падать — игнорируем
    pass