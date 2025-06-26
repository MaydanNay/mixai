import asyncio

from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

_bot_handlers = {}

from contextvars import ContextVar
bot_handlers: ContextVar[dict] = ContextVar('bot_handlers', default={})

async def get_bot_handler(agent_id: str, access_token: str, channel: str, phone_number_id: str = None, agent_name: str = None) -> UserMessageHandler:
    if agent_id not in _bot_handlers:
        handler = UserMessageHandler(
            agent_id, 
            process_callback=process_callback, 
            access_token=access_token, 
            channel=channel,
            phone_number_id=phone_number_id,
            agent_name=agent_name
        )
        await handler.start()
        _bot_handlers[agent_id] = handler
    return _bot_handlers[agent_id]

async def cleanup_bot_handlers():
    global _bot_handlers
    for agent_id in list(_bot_handlers.keys()):
        if not _bot_handlers[agent_id].is_active():
            del _bot_handlers[agent_id]

async def periodic_cleanup():
    while True:
        await cleanup_bot_handlers()
        await asyncio.sleep(3600)
asyncio.create_task(periodic_cleanup())