import re
import os
import json
import logging
import asyncio
from cryptography.fernet import Fernet
from fastapi import HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect
from datetime import datetime as _dt, timezone as _tz
from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.modules.clients.chat.controllers.conn_manager import ConnectionAgent
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback
from src.database.db_queries_history import delete_bot_customer_history, insert_bot_customer_messages, get_bot_customer_messages
from src.modules.clients.chat.utils.chat_utils import normalize_attachments

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    raise ValueError("ENCRYPTION_KEY не задан в переменных окружения")
cipher = Fernet(ENCRYPTION_KEY)

def chat_agent(mixs_router: APIRouter, templates):
    _bot_handlers = {}
    manager = ConnectionAgent()
    access_token = "1"
    customer_name = "Maydan"
    # agent_id = "17841469658549096"
    # agent_name = "foryouflowers"
    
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
    async def websocket_chat(websocket: WebSocket, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            await websocket.close(code=1008)
            return
        
        business_id = current_user.get("business_id")
        if not business_id:
            await websocket.close(code=1008)
            return 
        
        business_id = str(business_id)
        
        # Берём agent_id из БД
        result = await db_conn.execute_query("""
            SELECT agent_id FROM role.businesses 
            WHERE business_id = $1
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
                except Exception as e:
                    logger.exception("Ошибка чтения websocket JSON: %s", e)
                    continue

                # Обработка служебных типов (ping/pong и т.д.)
                msg_type = data.get("type")
                if msg_type == "ping":
                    try:
                        await websocket.send_json({"type": "pong"})
                    except Exception:
                        pass
                    continue

                # Поддерживаем старые/разные формы: payload может быть { message: {...} }
                raw_message = data.get("message") if isinstance(data.get("message"), (dict, str)) else None
                if raw_message is None:
                    raw_message = {
                        "text_response": data.get("text_response") or data.get("content") or "",
                        "attachments": data.get("attachments", [])
                    }

                # Нормализуем текст и вложения
                if isinstance(raw_message, dict):
                    user_msg = raw_message.get("text_response") or raw_message.get("content") or raw_message.get("text") or ""
                    attachments = raw_message.get("attachments") or []
                elif isinstance(raw_message, str):
                    user_msg = raw_message
                    attachments = []
                else:
                    user_msg = ""
                    attachments = []

                if not user_msg and not attachments:
                    continue

                # Нормализуем формат вложений к единому виду [{type, url}, ...]
                try:
                    attachments = normalize_attachments(attachments)
                except Exception:
                    logger.exception("normalize_attachments failed, falling back to raw attachments")
                    attachments = attachments if isinstance(attachments, list) else []

                # СОХРАНЯЕМ сообщение пользователя в память
                try:
                    await insert_bot_customer_messages(
                        business_id=business_id,
                        agent_id=agent_id,
                        service="ws",
                        customer_id=business_id,
                        customer_message={"role": "user", "content": user_msg, "attachments": attachments},
                    )
                except Exception:
                    logger.exception("Ошибка сохранения сообщения в историю")
                
                # подготовим списки URL изображений (и, при необходимости, других типов)
                image_urls = [att.get("url") for att in attachments if isinstance(att, dict) and att.get("type") == "image"]
                file_urls = [att.get("url") for att in attachments if isinstance(att, dict) and att.get("type") != "image"]

                logger.info("WS received message for business_id=%s user_msg=%r attachments=%s", business_id, user_msg, {
                    "images": len(image_urls), "files": len(file_urls)
                })

                # Отправляем сообщение в обработчик бота
                try:
                    bot_handler = await get_bot_handler(agent_id, access_token, manager, customer_name)
                    await bot_handler.add_message(business_id, user_msg, None, image_urls or None, None, None, None)
                except asyncio.TimeoutError:
                    try:
                        await websocket.send_json({"error": "Превышено время ожидания ответа"})
                    except Exception:
                        pass
                    break
                except Exception as e:
                    logger.error(f"Ошибка обработки сообщения: {e}", exc_info=True)
                    try:
                        await websocket.send_json({"error": "Внутренняя ошибка сервера"})
                    except Exception:
                        pass
                # try:
                #     # вариант: вызвать flush_all чтобы финализировать и уведомить процессор
                #     await bot_handler.flush_all()
                # except Exception:
                #     logger.exception("flush_all failed")
        except Exception as e:
            logger.error(f"Unexpected error in websocket_chat: {e}", exc_info=True)
        finally:
            try:
                manager.disconnect_agent(business_id)
            except Exception:
                logger.exception("Ошибка при отключении менеджера")
            try:
                await websocket.close()
            except:
                pass




    def _normalize_msg(raw):
        """Возвращает dict {'role','content'} из raw (str/json/dict/list/bytes).
        """
        if raw is None:
            return {"role": "assistant", "content": "", "attachments": []}

        # Если это строка — пробуем распарсить JSON, иначе вернём как текст
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except Exception:
                return {"role": "assistant", "content": raw, "attachments": []}
            raw = parsed

        # bytes -> декодируем
        if isinstance(raw, (bytes, bytearray)):
            try:
                return _normalize_msg(raw.decode("utf-8"))
            except Exception:
                return {"role": "assistant", "content": str(raw), "attachments": []}

        # dict — ищем поля role/content/message/text
        if isinstance(raw, dict):
            role = raw.get("role") or raw.get("sender") or raw.get("actor") or "assistant"
            content = raw.get("content") or raw.get("message") or raw.get("text") or ""
            attachments = raw.get("attachments") or []
            if not attachments and isinstance(raw.get("payload"), dict):
                attachments = raw["payload"].get("attachments") or raw["payload"].get("urls") or []

            return {"role": role, "content": content, "attachments": attachments}

        # list/tuple — ищем dict внутри или [role, content]
        if isinstance(raw, (list, tuple)):
            for item in raw:
                if isinstance(item, dict):
                    return _normalize_msg(item)
            if len(raw) >= 2 and isinstance(raw[0], str):
                return {"role": raw[0], "content": str(raw[1]), "attachments": []}
            return {"role": "assistant", "content": " ".join(map(str, raw)), "attachments": []}

        return {"role": "assistant", "content": str(raw), "attachments": []}

    @mixs_router.get("/chat/history/{customer_id}")
    async def get_history(request: Request, customer_id: str, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = current_user.get("business_id")
        if str(business_id) != str(customer_id):
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        
        # Получаем agent_id
        row = await db_conn.execute_query("""
            SELECT agent_id FROM role.businesses 
            WHERE business_id = $1
        """, params=(business_id,))
        if not row or not row[0]["agent_id"]:
            raise HTTPException(404, "Agent not found")
        agent_id = row[0]["agent_id"]

        # Читаем историю из БД
        messages = []
        rows = await get_bot_customer_messages(business_id, agent_id, customer_id)

        for r in rows:
            created_at_raw = r.get("created_at")
            created_dt = None
            if isinstance(created_at_raw, _dt):
                created_dt = created_at_raw
            elif isinstance(created_at_raw, str):
                try:
                    created_dt = _dt.fromisoformat(created_at_raw)
                except Exception:
                    try:
                        created_dt = _dt.strptime(created_at_raw, "%Y-%m-%d %H:%M:%S.%f%z")
                    except Exception:
                        try:
                            created_dt = _dt.strptime(created_at_raw, "%Y-%m-%d %H:%M:%S.%f")
                        except Exception:
                            created_dt = None

            # Сделаем datetime aware (если он существовал, но был naive)
            if isinstance(created_dt, _dt) and created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=_tz.utc)

            # helper to append message item
            def _append(field, default_role):
                raw_msg = r.get(field)
                if not raw_msg:
                    return
                
                parsed = _normalize_msg(raw_msg)
                iso = created_dt.astimezone(_tz.utc).isoformat() if isinstance(created_dt, _dt) else (str(created_at_raw) if created_at_raw else "")
                messages.append({
                    "role": parsed.get("role", default_role),
                    "content": parsed.get("content", ""),
                    "attachments": parsed.get("attachments", []),
                    "created_at": iso
                })

            try:
                _append("customer_message", "user")
                _append("assistant_response", "assistant")
            except Exception as e:
                logger.exception("get_history: error normalizing record id=%r: %s", r.get("id") or "(no id)", e)

        # сортируем — переводим ISO строки обратно в datetime для корректного порядка,
        # пустые строки рассматриваем как самый ранний
        def _sort_key(m):
            ca = m.get("created_at") or ""
            if not ca:
                return _dt.min.replace(tzinfo=_tz.utc)
            try:
                return _dt.fromisoformat(ca)
            except Exception:
                return _dt.min.replace(tzinfo=_tz.utc)

        messages.sort(key=_sort_key)

        return JSONResponse(messages)


    @mixs_router.delete("/chat/history/{customer_id}")
    async def clear_history(request: Request, customer_id: str, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = current_user.get("business_id")
        if str(business_id) != str(customer_id):
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        
        # Получаем agent_id
        result = await db_conn.execute_query("""
            SELECT agent_id FROM role.businesses 
            WHERE business_id = $1
        """, params=(business_id,))
        if not result or not result[0]["agent_id"]:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        agent_id = result[0]["agent_id"]

        # Удаляем из БД
        await delete_bot_customer_history(business_id, agent_id, customer_id)

        return JSONResponse({"status": "ok"})
