from fastapi import APIRouter, Request
import hashlib
import hashlib
import os
import json
import hmac
import hashlib
import logging
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query, Header

from src.database.db_queries_bot import bot_db
from src.database.db_connection import db_conn
from src.modules.bot.handler.handler_whatsapp import handler_whatsapp
from src.modules.bot.handler.handler_instagram import handler_instagram
from src.modules.bot.services.user_message_handler import UserMessageHandler, process_callback

# Функция-заглушка для генерации ответа от чат-бота
def get_ai_response(user_message: str) -> str:
    # Здесь можно интегрировать реальный AI, например, OpenAI API
    return f"AI ответил: {user_message}"

def chat(mixs_router: APIRouter, templates):
    # Эндпоинт для обработки POST-запросов
    @mixs_router.post("/chat")
    async def chat_post(request: Request):
        data = await request.json()
        user_message_text = data.get("message")
        if not user_message_text:
            return {"error": "Сообщение не предоставлено"}
        
        # Глобальный словарь для хранения экземпляров обработчиков по bot_id
        _bot_handlers = {}

        bot_id = "111"
        access_token = "111"
        user_id = "111"
        user_audio_transcription = None
        user_url_image = None
        user_url_share = None
        user_url_story = None
        user_reply_to_message_id = None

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
                user_id, user_message_text, user_audio_transcription, 
                user_url_image, user_url_share, user_url_story, user_reply_to_message_id
            )
        except Exception as add_msg_err:
            logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
            return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})
        
        response_ai = get_ai_response(user_message_text)
        return {"response": response_ai}

    # Эндпоинт для обработки GET-запросов
    @mixs_router.get("/chat")
    async def chat_get(request: Request):
        return templates.TemplateResponse("chat.html", {"request": request})