# import asyncio
# import logging
# from fastapi import APIRouter, Request, WebSocket

# from src.modules.clients.chat.controllers.conn_manager import ConnectionManager
# from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# # Настройка логирования
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# def chat(mixs_router: APIRouter, templates):
#     agent_id = "17841469658549096"
#     access_token = "1"
#     customer_id = "111"
#     customer_name = "Maydan"
#     agent_name = "AI_consultant_a_fasad_07"
    
#     _bot_handlers = {}
#     manager = ConnectionManager()

#     async def get_bot_handler(
#         agent_id: str, access_token: str, manager: str, customer_name: str, agent_name: str
#     ) -> UserMessageHandler:
#         if agent_id not in _bot_handlers:
#             handler = UserMessageHandler(
#                 agent_id, 
#                 process_callback = process_callback, 
#                 access_token = access_token, 
#                 channel = "ws", 
#                 manager = manager,
#                 customer_name = customer_name,
#                 agent_name = agent_name,
#             )
#             await handler.start()
#             _bot_handlers[agent_id] = handler
#         return _bot_handlers[agent_id]

#     @mixs_router.get("/business/chat")
#     async def chat_get(request: Request):
#         return templates.TemplateResponse("chat.html", {"request": request})

#     @mixs_router.websocket("/business/ws/chat")
#     async def websocket_chat(websocket: WebSocket):
#         await manager.connect(websocket, customer_id)
#         try:
#             while True:
#                 data = await websocket.receive_json()
#                 try:
#                     user_msg = data.get("message", "")
#                     bot_handler = await get_bot_handler(
#                         agent_id, 
#                         access_token,
#                         manager,
#                         customer_name,
#                         agent_name
#                     )
#                     await bot_handler.add_message(customer_id, user_msg, None, None, None, None, None)
#                 except asyncio.TimeoutError:
#                     await websocket.send_json({"error": "Превышено время ожидания ответа"})
#                     return
#         except Exception as e:
#             logging.error(f"WebSocket closed with error: {e}")
#             await websocket.close()




import asyncio
import logging
from fastapi import APIRouter, Request, WebSocket

from src.modules.clients.chat.controllers.conn_manager import ConnectionManager
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def chat(mixs_router: APIRouter, templates):
    agent_id = "17841469658549096"
    access_token = "1"
    customer_id = "111"
    customer_name = "Maydan"
    agent_name = "AI_consultant_a_fasad_07"
    
    _bot_handlers = {}
    manager = ConnectionManager()

    async def get_bot_handler(agent_id: str, access_token: str) -> UserMessageHandler:
        if agent_id not in _bot_handlers:
            handler = UserMessageHandler(
                agent_id, 
                process_callback = process_callback, 
                access_token = access_token, 
                channel = "ws", 
                manager = manager,
                customer_name = customer_name,
                agent_name = agent_name,
            )
            await handler.start()
            _bot_handlers[agent_id] = handler
        return _bot_handlers[agent_id]

    @mixs_router.get("/business/chat")
    async def chat_get(request: Request):
        return templates.TemplateResponse("chat.html", {"request": request})

    @mixs_router.websocket("/business/ws/chat")
    async def websocket_chat(websocket: WebSocket):
        await manager.connect(websocket, customer_id)
        try:
            while True:
                data = await websocket.receive_json()
                user_msg = data.get("message", "")
                logging.info(user_msg)

                try:
                    bot_handler = await get_bot_handler(agent_id, access_token)
                    await bot_handler.add_message(customer_id, user_msg, None, None, None, None, None)
                except asyncio.TimeoutError:
                    await websocket.send_json({"error": "Превышено время ожидания ответа"})
                    return
        except Exception as e:
            logging.error(f"WebSocket closed with error: {e}")
            await websocket.close()