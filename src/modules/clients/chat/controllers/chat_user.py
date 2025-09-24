import json
import logging
from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Depends, Request

from src.database.db_connection import db_conn
from src.modules.clients.chat.utils.chat_utils import normalize_attachments
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


async def a(user_id):
    contacts = await db_conn.execute_query('''
        SELECT ct.contact_id, ct.contact_name, ct.contact_avatar, ct.service, lm.role, lm.message, lm.created_at
        FROM chats.contacts ct
        LEFT JOIN LATERAL (
            SELECT role, message, created_at
            FROM (
                SELECT 'contact' as role, contact_message as message, created_at
                FROM chats.contact_messages ctm
                WHERE ctm.contact_id = ct.contact_id AND ctm.contact_message IS NOT NULL
                UNION ALL
                                            
                SELECT 'user' as role, user_response as message, created_at
                FROM chats.contact_messages ctm
                WHERE ctm.contact_id = ct.contact_id AND ctm.user_response IS NOT NULL
            ) all_messages
            ORDER BY created_at DESC
            LIMIT 1
        ) lm ON TRUE
        WHERE ct.user_id = $1
        ORDER BY lm.created_at DESC
    ''', params=(user_id,), fetch=True)
    
    ready = []
    for contact in contacts:
        if contact["message"]:
            try:
                msg = json.loads(contact["message"])
            except json.JSONDecodeError:
                msg = {"content": contact["message"]}
        else:
            msg = {"content": ""}

        text = msg.get("content", "") or ""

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

        last_time = contact["created_at"].isoformat() if contact["created_at"] else ""

        # Определяем статус "непрочитано" - если последнее сообщение от клиента
        unread = contact["role"] == "contact"

        ready.append({
            "service": contact["service"],
            "customer_id": str(contact["contact_id"]),
            "customer_name": contact["contact_name"],
            "customer_avatar": contact["contact_avatar"] or "/chat/images/defaultavatar.png",
            "last_message": preview,
            "last_time": last_time,
            "unread": unread
        })
    return ready


def chat_user(mixs_router: APIRouter, templates):
    @mixs_router.get("/api/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        user_id = str(current_user.get("user_id"))
        ready = await a(user_id)

        return ready


    @mixs_router.get("/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        
        role = current_user.get("role")
        user_id = str(current_user.get("user_id"))
        is_manager = current_user.get("is_manager")
        is_business = current_user.get("is_business")
        
        # Определяем, владеет ли этой страницей текущий пользователь
        is_owner = bool(current_user.get("mxr"))

        ready = await a(user_id)
        logging.info(f"user_id: {user_id}, is_owner: {is_owner}")
        logging.info(f"Chats fetched: {ready}")

        return templates.TemplateResponse("chats.html", {
            "request": request, 
            "role": role, 
            "chats": ready, 
            "is_owner": is_owner,
            "is_manager": is_manager, 
            "is_business": is_business,
            "business_id": None
        })


    @mixs_router.get("/{service}/{contact_id}/messages")
    async def get_history(request: Request, service: str, contact_id: str, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        user_id = str(current_user.get("user_id"))

        history = []
        rows = await db_conn.execute_query('''
            SELECT contact_id, contact_name, user_response, created_at
            FROM chats.contact_messages
            WHERE user_id = $1 AND contact_id = $2
        ''', params=(user_id, contact_id), fetch=True)
        if not rows:
            return {"history": []}
        
        logging.info(f"[get_history] rows: {rows}")

        for row in rows:
            created_at = row["created_at"].isoformat()

            # Обработка contact_message
            cm = row["contact_message"]
            if cm:
                cm_dict = json.loads(cm)
                contact_atts = normalize_attachments(cm_dict.get("attachments"))
                history.append({
                    "role": "contact", 
                    "message": {
                        "text_response": cm_dict.get("content", ""),
                        "attachments": contact_atts
                    }, 
                    "created_at": created_at
                })

            # Обработка ответа пользователя
            ur = row["user_response"]
            if ur:
                ur_dict = json.loads(ur)
                user_atts = normalize_attachments(ur_dict.get("attachments"))
                history.append({
                    "role": "user", 
                    "message": {
                        "text_response": ur_dict.get("content", ""),
                        "attachments": user_atts
                    }, 
                    "created_at": created_at
                })

        return {"history": history}


    @mixs_router.post("/api/chats/{contact_id}/clear")
    async def clear_chat_history(request: Request, contact_id: str, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        user_id = current_user.get("user_id")

        # Удаляем все сообщения этого чата
        await db_conn.execute_query('''
            DELETE FROM chats.contact_messages
            WHERE user_id = $1 AND contact_id = $2
        ''', params=(user_id, contact_id))

        return {"status": "ok"}


    @mixs_router.delete("/api/chats/{contact_id}")
    async def delete_chat(request: Request, contact_id: str, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь пожалуйста"
            return RedirectResponse(url="/login", status_code=303)
        user_id = current_user.get("user_id")
        
        # Удаляем записи в обеих таблицах
        await db_conn.execute_query('''
            DELETE FROM chats.contact_messages
            WHERE user_id = $1 AND contact_id = $2
        ''', params=(user_id, contact_id))

        await db_conn.execute_query('''
            DELETE FROM chats.contacts
            WHERE user_id = $1 AND contact_id = $2
        ''', params=(user_id, contact_id))

        return {"status": "ok"}