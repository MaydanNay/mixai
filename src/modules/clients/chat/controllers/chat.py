import os
import json
import logging
import uuid
from fastapi import HTTPException
from cryptography.fernet import Fernet
from datetime import datetime, timezone
from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn
from src.modules.clients.chat.controllers.conn_manager import manager_chat
from src.modules.auth.waba.waba_send_message import send_whatsapp_message
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.chat.utils.chat_utils import SUBDIRS, EXT_TO_MIME, sanitize_filename, normalize_attachments


async def a(business_id):
    customers = await db_conn.execute_query('''
        SELECT bc.customer_id, bc.customer_name, bc.customer_avatar, bc.service, lm.role, lm.message, lm.created_at
        FROM bots.bot_customers bc
        LEFT JOIN LATERAL (
            SELECT role, message, created_at
            FROM (
                SELECT 'customer' as role, customer_message as message, created_at
                FROM bots.bot_customer_messages bcm
                WHERE bcm.customer_id = bc.customer_id AND bcm.agent_id = bc.agent_id AND bcm.customer_message IS NOT NULL
                UNION ALL
                                            
                SELECT 'assistant' as role, assistant_response as message, created_at
                FROM bots.bot_customer_messages bcm
                WHERE bcm.customer_id = bc.customer_id AND bcm.agent_id = bc.agent_id AND bcm.assistant_response IS NOT NULL
                UNION ALL
                                            
                SELECT 'business' as role, business_response as message, created_at
                FROM bots.bot_customer_messages bcm
                WHERE bcm.customer_id = bc.customer_id AND bcm.agent_id = bc.agent_id AND bcm.business_response IS NOT NULL
            ) all_messages
            ORDER BY created_at DESC
            LIMIT 1
        ) lm ON TRUE
        WHERE bc.agent_id = $1::uuid
        ORDER BY lm.created_at DESC
    ''', params=(business_id,), fetch=True)
    # logging.info(f"[chat_get] customers: {customers}")

    ready = []
    
    for customer in customers:
        raw_msg = customer.get("message")

        # Нормализация: raw_msg может быть str (JSON), dict, list или None
        parsed = None
        if raw_msg is None:
            parsed = None
        elif isinstance(raw_msg, (dict, list)):
            parsed = raw_msg
        else:
            # raw_msg — скорее всего строка
            try:
                parsed = json.loads(raw_msg)
            except Exception:
                # не-JSON — оставим как есть (строка)
                parsed = raw_msg

        # Приводим parsed к dict (msg)
        if parsed is None:
            msg = {"content": ""}
        elif isinstance(parsed, dict):
            msg = parsed
        elif isinstance(parsed, list):
            # Если список объектов — возьмём первый словарь с контентом, иначе склеим примитивы
            first_dict = next((it for it in parsed if isinstance(it, dict)), None)
            if first_dict is not None:
                msg = first_dict
            else:
                # склеиваем элементы в одну строку
                msg = {"content": " ".join(str(it) for it in parsed if it is not None)}
        else:
            # примитив (int/str)
            msg = {"content": str(parsed)}



        # if customer["message"]:
        #     try:
        #         msg = json.loads(customer["message"])
        #     except json.JSONDecodeError:
        #         msg = {"content": customer["message"]}
        # else:
        #     msg = {"content": ""}

        # text = msg.get("content", "") or ""

        # безопасно вытаскиваем текст и вложения
        text = (msg.get("content") or "").strip()

        # Нормализуем вложения к единому виду [{type, url}, …]
        raw_atts = msg.get("attachments", []) or []
        normalized_atts = normalize_attachments(raw_atts)

        # Формируем превью сообщения
        if normalized_atts:
            first_url = normalized_atts[0]["url"]
            ext = first_url.rsplit(".", 1)[-1].lower()
            preview = "Изображение" if ext in ("jpg", "jpeg", "png", "gif", "gif") else "Файл"
        elif text.strip():
            preview = text
        else:
            preview = "Нет сообщений"

        last_time = customer["created_at"].isoformat() if customer["created_at"] else ""

        # Определяем статус "непрочитано" — если последнее сообщение от клиента
        unread = customer["role"] == "customer"

        # Приводим UUID к str — чтобы tojson и json.dumps работали
        customer_id = customer["customer_id"]
        if customer_id is not None:
            customer_id = str(customer_id)

        ready.append({
            "service": customer["service"],
            "customer_id": customer_id,
            "customer_name": customer["customer_name"],
            "customer_avatar": customer["customer_avatar"] or "/chat/images/defaultavatar.png",
            "last_message": preview,
            "last_time": last_time,
            "unread": unread
        })

    return ready


def chat(mixs_router: APIRouter, templates):
    @mixs_router.get("/business/api/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = current_user.get("business_id")
        agent_id = current_user.get("agent_id")
        # agent_id = agent_id

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = bool(current_user.get("mxr"))

        ready = await a(agent_id)

        return ready

    @mixs_router.get("/business/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        role = current_user.get("role")
        agent_id = current_user.get("agent_id")
        if role != "business" or not agent_id:
            logging.warning("Unauthorized or missing agent_id for business chats: %s", current_user)
            return []

        business_id = current_user.get("business_id")

        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = False
        if current_user:
            is_owner = bool(current_user.get("mxr"))

        ready = await a(agent_id)

        return templates.TemplateResponse("chats.html", {
            "request": request, "role": role, "chats": ready, "agent_id": agent_id, "is_owner": is_owner
        })

    @mixs_router.post("/api/set_manual_response")
    async def set_manual_response(request: Request):
        data = await request.json()
        customer_id = data.get("customer_id")
        agent_id = data.get("agent_id")
        manual_response = data.get("manual_response", True)
        expires_at = data.get("expires_at")
        
        if not customer_id or not agent_id:
            return {"status": "error", "message": "Missing customer_id or agent_id"}
        
        if manual_response:
            if expires_at is not None:
                if not isinstance(expires_at, (int, float)):
                    raise HTTPException(status_code=400, detail="expires_at должен быть числом (Unix timestamp)")
                expires_at_dt = datetime.fromtimestamp(expires_at, timezone.utc).replace(tzinfo=None)
            else:
                expires_at_dt = None
        else:
            expires_at_dt = None
        
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                agent_id, customer_id, manual_response, manual_response_expires_at)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (agent_id, customer_id)
            DO UPDATE 
                SET manual_response = $3, manual_response_expires_at = $4
        ''', params=(agent_id, customer_id, manual_response, expires_at_dt))
        
        return {"status": "ok", "expires_at": int(expires_at_dt.timestamp()) if expires_at_dt else None}
    
    @mixs_router.get("/{service}/{customer_id}/messages")
    async def get_history(service: str, customer_id: str, agent_id: str = Query(...)):
        history = []
        rows = await db_conn.execute_query('''
            SELECT agent_id, customer_id, customer_message, assistant_response, business_response, created_at
            FROM bots.bot_customer_messages
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id), fetch=True)
        if not rows:
            return {"history": [], "manual_response": False, "expires_at": None}
        
        logging.info(f"[get_history] rows: {rows}")

        for row in rows:
            created_at = row["created_at"].isoformat()

            # Обработка customer_message
            cm = row["customer_message"]
            if cm:
                cm_dict = json.loads(cm)
                customer_atts = normalize_attachments(cm_dict.get("attachments"))
                history.append({
                    "role": "customer", 
                    "message": {
                        "text_response": cm_dict.get("content", ""),
                        "attachments": customer_atts
                    }, 
                    "created_at": created_at
                })

            # Обработка ответа ассистента
            ar = row["assistant_response"]
            if ar:
                ar_dict = json.loads(ar)
                assistant_atts = normalize_attachments(ar_dict.get("attachments"))
                history.append({
                    "role": "assistant", 
                    "message": {
                        "text_response": ar_dict.get("content", ""),
                        "attachments": assistant_atts
                    }, 
                    "created_at": created_at
                })
            
            # Обработка ответа бизнеса
            br = row["business_response"]
            if br:
                br_dict = json.loads(br)
                business_atts = normalize_attachments(br_dict.get("attachments"))
                history.append({
                    "role": "business", 
                    "message": {
                        "text_response": br_dict.get("content", ""),
                        "attachments": business_atts
                    }, 
                    "created_at": created_at
                })

        # Получаем manual_response и manual_response_expires_at
        manual_response_row = await db_conn.execute_query('''
            SELECT manual_response, manual_response_expires_at
            FROM bots.bot_customers
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id), fetch=True)
        
        manual_response = manual_response_row[0]["manual_response"] if manual_response_row else False
        expires_at = manual_response_row[0]["manual_response_expires_at"]
        if expires_at:
            expires_at = int(expires_at.replace(tzinfo=timezone.utc).timestamp())
        else:
            expires_at = None

        # logging.info(f"history: {history}\n\n\n")
        logging.info(f"manual_response: {manual_response}, expires_at: {expires_at}")
        
        return {"history": history, "manual_response": manual_response, "expires_at": expires_at}

    @mixs_router.post("/api/chats/{customer_id}/clear")
    async def clear_chat_history(customer_id: str, agent_id: str = Query(...)):
        # Удаляем все сообщения этого чата
        await db_conn.execute_query('''
            DELETE FROM bots.bot_customer_messages
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id))

        return {"status": "ok"}

    @mixs_router.delete("/api/chats/{customer_id}")
    async def delete_chat(customer_id: str, agent_id: str = Query(...)):
        # Удаляем записи в обеих таблицах
        await db_conn.execute_query('''
            DELETE FROM bots.bot_customer_messages
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id))

        await db_conn.execute_query('''
            DELETE FROM bots.bot_customers
            WHERE agent_id = $1 AND customer_id = $2
        ''', params=(agent_id, customer_id))

        return {"status": "ok"}