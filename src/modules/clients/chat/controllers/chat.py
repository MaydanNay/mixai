import asyncio
import logging
from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import RedirectResponse

from src.database.db_connection import db_conn
from src.modules.clients.chat.controllers.conn_manager import ConnectionManager
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def chat(mixs_router: APIRouter, templates):
    # agent_id = "17841469658549096"
    access_token = "1"
    customer_name = "Maydan"
    # agent_name = "foryouflowers"
    
    _bot_handlers = {}
    manager = ConnectionManager()

    async def get_bot_handler(
        agent_id: str, access_token: str, manager: ConnectionManager, customer_name: str
    ) -> UserMessageHandler:
        if agent_id not in _bot_handlers:
            handler = UserMessageHandler(
                agent_id, 
                process_callback = process_callback, 
                access_token = access_token, 
                channel = "ws", 
                manager = manager,
                customer_name = customer_name,
            )
            await handler.start()
            _bot_handlers[agent_id] = handler
        return _bot_handlers[agent_id]


    @mixs_router.get("/chat")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_user_optional)):
        # Проверяем авторизацию
        if not current_user:
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Берём agent_id из базы данных
        result = await db_conn.execute_query("""
            SELECT agent_id FROM managers_and_businesses.businesses WHERE business_id = $1
        """, params=(business_id,))
        if not result or not result[0]["agent_id"]:
            return RedirectResponse(url="/business/login", status_code=303)
        agent_id = result[0]["agent_id"]
        
        return templates.TemplateResponse("chat.html", {"request": request})


    # @mixs_router.websocket("/ws/chat")
    # async def websocket_chat(websocket: WebSocket, current_user: dict = Depends(get_current_user_optional)):
    #     business_id = str(current_user.get("business_id"))
    #     if not business_id:
    #         await websocket.close(code=1008)
    #         return 
        
    #     agent_id = current_user.get("agent_id")
    #     if not agent_id:
    #         await websocket.close(code=1008)
    #         return
        
    #     await manager.connect(websocket, business_id)

    #     try:
    #         while True:
    #             try:
    #                 data = await websocket.receive_json()
    #             except WebSocketDisconnect:
    #                 break

    #             # Обработка сообщения
    #             user_msg = data.get("message", "")
    #             try:
    #                 bot_handler = await get_bot_handler(
    #                     agent_id, 
    #                     access_token,
    #                     manager,
    #                     customer_name,
    #                 )
    #                 await bot_handler.add_message(business_id, user_msg, None, None, None, None, None)
    #             except asyncio.TimeoutError:
    #                 try:
    #                     await websocket.send_json({"error": "Превышено время ожидания ответа"})
    #                 except Exception:
    #                     pass
    #                 break
    #             except Exception as e:
    #                 logger.error(f"Ошибка обработки сообщения: {e}", exc_info=True)
    #                 await websocket.send_json({"error": "Внутренняя ошибка сервера"})
    #     except Exception as e:
    #         logger.error(f"Unexpected error in websocket_chat: {e}", exc_info=True)
    #     finally:
    #         manager.disconnect(business_id)
    #         try:
    #             await websocket.close()
    #         except:
    #             pass


    @mixs_router.websocket("/ws/chat")
    async def websocket_chat(websocket: WebSocket, current_user: dict = Depends(get_current_user_optional)):
        business_id = str(current_user.get("business_id"))
        if not business_id:
            await websocket.close(code=1008)
            return 
        
        # Берём agent_id из базы данных
        result = await db_conn.execute_query("""
            SELECT agent_id FROM managers_and_businesses.businesses WHERE business_id = $1
        """, params=(business_id,))
        if not result or not result[0]["agent_id"]:
            await websocket.close(code=1008)
            return
        agent_id = result[0]["agent_id"]
        
        await manager.connect(websocket, business_id)
        
        try:
            while True:
                try:
                    data = await websocket.receive_json()
                except WebSocketDisconnect:
                    break

                user_msg = data.get("message", "")
                try:
                    bot_handler = await get_bot_handler(
                        agent_id, 
                        access_token,
                        manager,
                        customer_name,
                    )
                    await bot_handler.add_message(business_id, user_msg, None, None, None, None, None)
                except asyncio.TimeoutError:
                    try:
                        await websocket.send_json({"error": "Превышено время ожидания ответа"})
                    except Exception:
                        pass
                    break
                except Exception as e:
                    logger.error(f"Ошибка обработки сообщения: {e}", exc_info=True)
                    await websocket.send_json({"error": "Внутренняя ошибка сервера"})
        except Exception as e:
            logger.error(f"Unexpected error in websocket_chat: {e}", exc_info=True)
        finally:
            manager.disconnect(business_id)
            try:
                await websocket.close()
            except:
                pass