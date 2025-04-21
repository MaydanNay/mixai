from fastapi import APIRouter, Request
import logging
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query

from src.modules.bot.services.user_message_handler import UserMessageHandler, process_callback

# # Функция-заглушка для генерации ответа от чат-бота
# def get_ai_response(user_message: str) -> str:
#     # Здесь можно интегрировать реальный AI, например, OpenAI API
#     return f"AI ответил: {user_message}"

# Глобальный словарь для хранения экземпляров обработчиков по bot_id
_bot_handlers: dict[str, UserMessageHandler] = {}

def chat(mixs_router: APIRouter, templates):

    # Эндпоинт для обработки GET-запросов
    @mixs_router.get("/chat")
    async def chat_get(request: Request, message: str = Query(None)):
        if message:
            return {"response": message}
        return templates.TemplateResponse("chat.html", {"request": request})


    # Эндпоинт для обработки POST-запросов
    @mixs_router.post("/chat")
    async def chat_post(request: Request, background_tasks: BackgroundTasks,):
        data = await request.json()
        user_message_text = data.get("message")
        if not user_message_text:
            return {"error": "Сообщение не предоставлено"}
        
        bot_id = "111"
        access_token = "111"
        user_id = "111"

        async def get_bot_handler(bot_id: str, access_token: str) -> UserMessageHandler:
            if bot_id not in _bot_handlers:
                handler = UserMessageHandler(bot_id, process_callback=process_callback, access_token=access_token)
                await handler.start()
                _bot_handlers[bot_id] = handler
            return _bot_handlers[bot_id]

        # Получаем или создаем обработчик для данного bot_id и добавляем сообщение
        try:
            bot_handler = await get_bot_handler(bot_id, access_token)
            await bot_handler.add_message(
                user_id, user_message_text, None, 
                None, None, None, None
            )
        except Exception as add_msg_err:
            logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
            return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})