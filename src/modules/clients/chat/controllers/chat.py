from datetime import datetime

import json
import logging
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import RedirectResponse

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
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

    async def get_bot_handler(agent_id: str, access_token: str, manager: ConnectionManager, customer_name: str) -> UserMessageHandler:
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
        if not current_user:
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url="/business/login", status_code=303)
        
        return templates.TemplateResponse("chat.html", {"request": request})


    @mixs_router.websocket("/ws/chat")
    async def websocket_chat(websocket: WebSocket, current_user: dict = Depends(get_current_user_optional)):
        business_id = str(current_user.get("business_id"))
        if not business_id:
            await websocket.close(code=1008)
            return 
        
        # Берём agent_id из БД
        result = await db_conn.execute_query("""
            SELECT agent_id FROM managers_and_businesses.businesses WHERE business_id = $1
        """, params=(business_id,))
        if not result or not result[0]["agent_id"]:
            await websocket.close(code=1008)
            return
        agent_id = result[0]["agent_id"]
        
        # Регистрируем и запускаем websocket
        await manager.connect(websocket, business_id)
        try:
            while True:
                try:
                    data = await websocket.receive_json()
                except WebSocketDisconnect:
                    break

                # Обрабатываем сообщения пользователя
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


    # @mixs_router.get("/chats")
    # async def chat_get(request: Request, current_user: dict = Depends(get_current_user_optional)):
        # agent_id = current_user.get("agent_id")
        # business_id = current_user.get("business_id")
        # customers = await bot_db.get_bot_customers(agent_id)

        # # Приводим updated_at к строке
        # for c in customers:
        #     dt = c.get("updated_at")
        #     if isinstance(dt, datetime):
        #         # либо .isoformat(), либо .strftime("%Y-%m-%d %H:%M:%S")
        #         c["updated_at"] = dt.isoformat()

    #     logging.info(f"[chat_get] customers: {customers}")
    #     return templates.TemplateResponse("chats.html", {"request": request, "chats": customers, "agent_id": agent_id})
    

    @mixs_router.get("/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_user_optional)):
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        customers = await bot_db.get_bot_customers(agent_id)

        ready = []
        for c in customers:
            # распарсим JSON‑строку
            cm = json.loads(c["customer_message"]) if isinstance(c["customer_message"], str) else c["customer_message"]
            ar = c.get("assistant_response")
            if isinstance(ar, str):
                ar = json.loads(ar)

            last_msg = cm["content"] if cm else (ar["content"] if ar else "Нет сообщений")
            last_time = c["updated_at"].isoformat() if isinstance(c["updated_at"], datetime) else c["updated_at"]

            ready.append({
                "customer_id": c["customer_id"],
                "customer_name": c["customer_name"],
                "last_message": last_msg,
                "last_time": last_time
            })

        return templates.TemplateResponse("chats.html", {
            "request": request,
            "chats": ready,
            "agent_id": agent_id
        })


    @mixs_router.get("/{customer_id}/messages")
    async def get_history(customer_id: str, agent_id: str = Query(...)):
        # 1) проверим, есть ли такой контакт
        all_customers = await bot_db.get_bot_customers(agent_id)
        if not any(c["customer_id"] == customer_id for c in all_customers):
            raise HTTPException(status_code=404, detail="Контакт не найден")

        # 2) достаём историю
        rows = await bot_db.get_bot_customer_messages(agent_id, customer_id)
        history = []

        for row in rows:
            # 1) customer_message
            cm = row["customer_message"]
            if isinstance(cm, str):
                cm = json.loads(cm)  # теперь cm — dict
            history.append({
                "role": "user",
                "content": cm["content"],
                "created_at": row["created_at"].isoformat()  # или уже строка
            })

            # 2) assistant_response (аналогично, если не None)
            ar = row.get("assistant_response")
            if ar:
                if isinstance(ar, str):
                    ar = json.loads(ar)
                history.append({
                    "role": "assistant",
                    "content": ar["content"],
                    "created_at": row["created_at"].isoformat()
                })

        return {"history": history}