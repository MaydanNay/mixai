import httpx
from typing import Any

# from src.modules.bot.services.user_message_handler import UserMessageHandler

BASE_URL = "http://localhost:8080"

# # src/modules/bot/services/message_service.py
# class MessageService:
#     def __init__(self, handler: UserMessageHandler):
#         self.handler = handler

#     async def process(self, user_id: str, text: str):
#         await self.handler.add_message(user_id, text, None, None, None, None, None)
#         # здесь же можно генерировать ответ и возвращать его
#         return "сгенерированный ответ"

async def send_to_chat(message: str, user_id: str = "111") -> Any:
    """
    Отправляет JSON с полем "message" на /chat и возвращает ответ.
    """
    async with httpx.AsyncClient(base_url=BASE_URL) as client:
        resp = await client.post(
            "/chat",
            json={"message": message, "user_id": user_id}
        )
        resp.raise_for_status()
        return resp.json()
