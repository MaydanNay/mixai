# import json
# import asyncio
# import logging
# from fastapi import WebSocket
# from fastapi import APIRouter, Request
# from src.modules.bot.AI_Consultant.AI_consultant import AI_consultant
# from src.modules.bot.services.assistant_response_handler import assistant_response_handler

# def chat(mixs_router: APIRouter, templates):

#     ai = AI_consultant(bot_id="1", access_token="1", customer_id="111")

#     # Эндпоинт для обработки GET-запросов
#     @mixs_router.get("/chat")
#     async def chat_get(request: Request):
#         return templates.TemplateResponse("chat.html", {"request": request})

#     # Эндпоинт для обработки POST-запросов
#     @mixs_router.post("/chat")
#     async def chat_post(request: Request):
#         data = await request.json()
#         user_message_text = data.get("message")
#         if not user_message_text:
#             return {"error": "Сообщение не предоставлено"}

#         assistant_response: str = await asyncio.wait_for(ai.dispatch_user_message(user_message_text), timeout=60)
#         logging.info(assistant_response)
#         if not assistant_response:
#             raise RuntimeError("Ответ ассистента не получен.")
        
#         return {"response": assistant_response}

#     @mixs_router.websocket("/ws/chat")
#     async def websocket_chat(websocket: WebSocket):
#         await websocket.accept()
#         try:
#             while True:
#                 # Получаем сообщение от клиента
#                 data = await websocket.receive_json()
#                 user_text = data.get("message", "")
#                 # Достаём фрагменты ответа ассистента
#                 fragments = await ai.dispatch_user_message(user_text)
#                 # Отправляем каждый фрагмент по очереди
#                 for fragment in fragments:
#                     await websocket.send_text(fragment)
#         except Exception:
#             await websocket.close()


from fastapi import APIRouter, Request, WebSocket
from src.modules.bot.AI_Consultant.AI_consultant import AI_consultant

def chat(mixs_router: APIRouter, templates):
    ai = AI_consultant(bot_id="1", access_token="1", customer_id="111")

    @mixs_router.get("/chat")
    async def chat_get(request: Request):
        return templates.TemplateResponse("chat.html", {"request": request})

    @mixs_router.post("/chat")
    async def chat_post(request: Request):
        data = await request.json()
        user_text = data.get("message", "")
        if not user_text:
            return {"error": "Сообщение не предоставлено"}

        # если вы всё ещё хотите отвечать одним блоком
        # fragments = await ai.dispatch_user_message(user_text)
        # объединяем всё в одну строку
        # return {"response": fragments and fragments[-1] or ""}

    @mixs_router.websocket("/ws/chat")
    async def websocket_chat(websocket: WebSocket):
        await websocket.accept()
        try:
            while True:
                data = await websocket.receive_json()
                user_text = data.get("message", "")
                # получаем все фрагменты
                fragments = await ai.dispatch_user_message(user_text)
                # шлем по одному
                # for fragment in fragments:
                await websocket.send_text(fragments)

        except Exception:
            await websocket.close()
