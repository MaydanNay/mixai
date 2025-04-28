import asyncio
import json
import logging
from fastapi import APIRouter, Request, WebSocket
from fastapi.responses import JSONResponse

from src.modules.bots.agent.agent import AI_consultant
from src.modules.clients.agents.agent import AI_assistant
from src.modules.bots.utils.image_processing import process_user_message
from src.modules.bots.handler.handler_agent_response import assistant_response_handler
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def chat(mixs_router: APIRouter, templates):
    bot_id = "1"
    access_token = "1"
    customer_id = "111"
    _bot_handlers = {}

    ai = AI_consultant(bot_id=bot_id, access_token=access_token, customer_id=customer_id)
    # ai = AI_assistant(bot_id=bot_id, access_token=access_token, customer_id=customer_id)

    async def get_bot_handler(bot_id: str, access_token: str) -> UserMessageHandler:
        if bot_id not in _bot_handlers:
            handler = UserMessageHandler(bot_id, process_callback=process_callback, access_token=access_token)
            await handler.start()
            _bot_handlers[bot_id] = handler
        return _bot_handlers[bot_id]

    @mixs_router.get("/chat")
    async def chat_get(request: Request):
        return templates.TemplateResponse("chat.html", {"request": request})

    @mixs_router.websocket("/ws/chat")
    async def websocket_chat(websocket: WebSocket):
        await websocket.accept()
        try:
            while True:
                data = await websocket.receive_json()
                user_msg = data.get("message", "")
                logging.info(user_msg)

                # Получаем или создаем обработчик для данного bot_id и добавляем сообщение
                try:
                    bot_handler = await get_bot_handler(bot_id, access_token)
                    user_message = await bot_handler.add_message(customer_id, user_msg, None, None, None, None, None)
                except Exception as add_msg_err:
                    logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
                    return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})
        
                # Запрос к агенту
                try:
                    assistant_raw = await asyncio.wait_for(ai.invoke_for_user(user_message, bot_id), timeout=60)
                    logging.info(f"[websocket_chat] assistant_raw:{json.dumps(assistant_raw, indent=2, ensure_ascii=False, default=str)}")

                    if not assistant_raw:
                        await websocket.send_json({"error": "Ответ ассистента не получен"})
                        return
                except asyncio.TimeoutError:
                    await websocket.send_json({"error": "Превышено время ожидания ответа"})
                    return
                
                # Разбиваем и чистим ответ на блоки
                assistant_blocks = await assistant_response_handler.process_and_split_block_response(
                    assistant_raw, max_length=999
                )
                for block in assistant_blocks:                    
                    await websocket.send_json({
                        "text_response": block.get("text_response", "") or "" ,
                        "image_response": block.get("image_response", "") or process_user_message(block.get("text_response"))
                    })
        except Exception as e:
            logging.error(f"WebSocket closed with error: {e}")
            await websocket.close()
