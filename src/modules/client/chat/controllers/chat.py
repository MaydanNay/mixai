import asyncio
import json
from fastapi import APIRouter, Request
import logging

from src.modules.bot.services.assistant_response_handler import assistant_response_handler
from src.modules.bot.AI_Consultant.AI_consultant import AI_consultant

def chat(mixs_router: APIRouter, templates):
    # Эндпоинт для обработки GET-запросов
    @mixs_router.get("/chat")
    async def chat_get(request: Request):
        return templates.TemplateResponse("chat.html", {"request": request})

    # Эндпоинт для обработки POST-запросов
    @mixs_router.post("/chat")
    async def chat_post(request: Request):
        data = await request.json()
        user_message_text = data.get("message")
        if not user_message_text:
            return {"error": "Сообщение не предоставлено"}
        
        bot_id = "1"
        access_token = "1" 
        customer_id = "111"

        ai = AI_consultant(bot_id, access_token, customer_id)
        assistant_response: str = await asyncio.wait_for(ai.dispatch_user_message(user_message_text), timeout=60)
        logging.info(assistant_response)
        if not assistant_response:
            raise RuntimeError("Ответ ассистента не получен.")
        
        return {"response": assistant_response}
    