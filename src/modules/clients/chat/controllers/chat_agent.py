import re
import os
import json
import logging
import asyncio
from datetime import datetime
from cryptography.fernet import Fernet
from fastapi import HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.modules.clients.chat.controllers.conn_manager import ConnectionAgent
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback
from src.database.db_queries_history import delete_bot_customer_history, insert_bot_customer_messages, get_bot_customer_messages

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

cipher = Fernet(os.getenv("ENCRYPTION_KEY"))
if not os.getenv("ENCRYPTION_KEY"):
    raise ValueError("ENCRYPTION_KEY не задан в переменных окружения")

def chat_agent(mixs_router: APIRouter, templates):
    # agent_id = "17841469658549096"
    access_token = "1"
    customer_name = "Maydan"
    # agent_name = "foryouflowers"
    
    _bot_handlers = {}
    manager = ConnectionAgent()

    async def get_bot_handler(agent_id: str, access_token: str, manager: ConnectionAgent, customer_name: str) -> UserMessageHandler:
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
    async def chat_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
        
        return templates.TemplateResponse("chat-agent.html", {
            "request": request, "business_id": business_id
        })


    @mixs_router.websocket("/ws/chat")
    async def websocket_chat(request: Request, websocket: WebSocket, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        if not business_id:
            await websocket.close(code=1008)
            return 
        
        # Берём agent_id из БД
        result = await db_conn.execute_query("""
            SELECT agent_id FROM role.businesses WHERE business_id = $1
        """, params=(business_id,))
        if not result or not result[0]["agent_id"]:
            await websocket.close(code=1008)
            return
        agent_id = result[0]["agent_id"]
        
        # Регистрируем и запускаем websocket
        await manager.connect_agent(websocket, business_id)
        try:
            while True:
                try:
                    data = await websocket.receive_json()
                except WebSocketDisconnect:
                    break

                # Обрабатываем сообщения пользователя
                user_msg = data.get("message", "")

                # СОХРАНЯЕМ сообщение пользователя в память
                await insert_bot_customer_messages(
                    business_id=business_id,
                    agent_id=agent_id,
                    service="ws",
                    customer_id=business_id,
                    customer_message={"role": "user", "content": user_msg},
                )
                try:
                    bot_handler = await get_bot_handler(agent_id, access_token, manager, customer_name)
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
            manager.disconnect_agent(business_id)
            try:
                await websocket.close()
            except:
                pass





    @mixs_router.get("/chat/history/{customer_id}")
    async def get_history(request: Request, customer_id: str, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        if business_id != customer_id:
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        
        # Получаем agent_id
        row = await db_conn.execute_query("""
            SELECT agent_id FROM role.businesses WHERE business_id=$1
        """, params=(business_id,))
        if not row or not row[0]["agent_id"]:
            raise HTTPException(404, "Agent not found")
        agent_id = row[0]["agent_id"]

        # Читаем историю из БД
        messages = []
        rows = await get_bot_customer_messages(business_id, agent_id, customer_id)
        for r in rows:
            if r.get("customer_message"):
                msg = json.loads(r["customer_message"])
                messages.append({
                    "role": msg.get("role","user"),
                    "content": msg.get("content",""),
                    "created_at": r["created_at"]
                })
            if r.get("assistant_response"):
                msg = json.loads(r["assistant_response"])
                messages.append({
                    "role": msg.get("role","assistant"),
                    "content": msg.get("content",""),
                    "created_at": r["created_at"]
                })

        # Сортируем по времени
        messages.sort(key=lambda m: m["created_at"])

        return JSONResponse(messages)




    @mixs_router.delete("/chat/history/{customer_id}")
    async def clear_history(request: Request, customer_id: str, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        if business_id != customer_id:
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        
        # Получаем agent_id
        result = await db_conn.execute_query("""
            SELECT agent_id FROM role.businesses WHERE business_id = $1
        """, params=(business_id,))
        if not result or not result[0]["agent_id"]:
            raise HTTPException(status_code=404, detail="Agent not found")
        agent_id = result[0]["agent_id"]

        # Удаляем из БД
        await delete_bot_customer_history(business_id, agent_id, customer_id)

        return JSONResponse({"status": "ok"})
