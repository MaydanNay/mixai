import json
import logging
from uuid import UUID
from datetime import datetime, timezone
import uuid
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi import APIRouter, Depends, Request, HTTPException, Query

from src.database.db_connection import db_conn
from src.modules.clients.chat.controllers.conn_manager import WSCONN_AGENT
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.database.db_queries_history import delete_bot_customer_history, get_bot_customer_messages


def _normalize_msg(raw):
    """Возвращает dict {'role','content'} из raw (str/json/dict/list/bytes).
    """
    if raw is None:
        return {"role": "assistant", "content": "", "attachments": []}

    # Если это строка - пробуем распарсить JSON, иначе вернём как текст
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

    # dict - ищем поля role/content/message/text
    if isinstance(raw, dict):
        role = raw.get("role") or raw.get("sender") or raw.get("actor") or "assistant"
        content = raw.get("content") or raw.get("message") or raw.get("text") or ""
        attachments = raw.get("attachments") or []
        if not attachments and isinstance(raw.get("payload"), dict):
            attachments = raw["payload"].get("attachments") or raw["payload"].get("urls") or []

        return {"role": role, "content": content, "attachments": attachments}

    # list/tuple - ищем dict внутри или [role, content]
    if isinstance(raw, (list, tuple)):
        for item in raw:
            if isinstance(item, dict):
                return _normalize_msg(item)
        if len(raw) >= 2 and isinstance(raw[0], str):
            return {"role": raw[0], "content": str(raw[1]), "attachments": []}
        return {"role": "assistant", "content": " ".join(map(str, raw)), "attachments": []}

    return {"role": "assistant", "content": str(raw), "attachments": []}


def _append(field, default_role, r, created_dt, created_at_raw, messages):
    raw_msg = r.get(field)
    if not raw_msg:
        return
    
    parsed = _normalize_msg(raw_msg)
    iso = created_dt.astimezone(timezone.utc).isoformat() if isinstance(created_dt, datetime) else (str(created_at_raw) if created_at_raw else "")
    messages.append({
        "role": parsed.get("role", default_role),
        "content": parsed.get("content", ""),
        "attachments": parsed.get("attachments", []),
        "created_at": iso
    })


def chat_agent(mixs_router: APIRouter, templates):
    @mixs_router.get("/chat")
    async def chat_get(
        request: Request,
        agent_id: str,
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
        agent_name = ""

        # если пришёл agent_id - проверяем право владения
        if agent_id:
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_role
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id), fetch=True)
            if rows:
                agent_id = str(rows[0]["agent_id"])
                agent_name = rows[0]["agent_name"]
                agent_role = rows[0]["agent_role"]
        
        return templates.TemplateResponse("chat-agent.html", {
            "request": request, "business_id": business_id, "agent_name": agent_name, "agent_role": agent_role
        })


    @mixs_router.get("/chat/history/{agent_id}")
    async def get_history(
        request: Request, 
        agent_id: str | UUID = None,
        test: bool = Query(False),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = current_user.get("business_id")
        
        agent_name = ""
        thread_id = None
        messages = []

        # если пришёл agent_id - проверяем право владения
        if agent_id:
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id), fetch=True)
            if rows:
                agent_id = str(rows[0]["agent_id"])
                agent_name = rows[0]["agent_name"]

        # Ищем уже существующий thread_id
        rows_thread = await db_conn.execute_query('''
            SELECT thread_id
            FROM bots.bot_customers
            WHERE business_id = $1 AND customer_id = $2
            ORDER BY
                created_at DESC
            LIMIT 1
        ''', params=(business_id, agent_id), fetch=True)
        if rows_thread:
            thread_id = str(rows_thread[0]["thread_id"])
        else:
            thread_id = str(uuid.uuid4())

        if test:
            # Получаем историю из буфера
            buf = WSCONN_AGENT.get_buffer(str(agent_id))
            return buf
        else:
            # Читаем историю из БД
            try:
                rows = await get_bot_customer_messages(business_id, agent_id, thread_id)
            except Exception as e:
                logging.exception("get_history: error fetching history for business_id=%r agent_id=%r thread_id=%r: %s", business_id, agent_id, thread_id, e)
                rows = []
                
            for r in rows:
                created_dt = None
                created_at_raw = r.get("created_at")
                if isinstance(created_at_raw, datetime):
                    created_dt = created_at_raw
                elif isinstance(created_at_raw, str):
                    try:
                        created_dt = datetime.fromisoformat(created_at_raw)
                    except Exception:
                        try:
                            created_dt = datetime.strptime(created_at_raw, "%Y-%m-%d %H:%M:%S.%f%z")
                        except Exception:
                            try:
                                created_dt = datetime.strptime(created_at_raw, "%Y-%m-%d %H:%M:%S.%f")
                            except Exception:
                                created_dt = None

                # Сделаем datetime aware (если он существовал, но был naive)
                if isinstance(created_dt, datetime) and created_dt.tzinfo is None:
                    created_dt = created_dt.replace(tzinfo=timezone.utc)

                try:
                    _append("customer_message", "user", r, created_dt, created_at_raw, messages)
                    _append("assistant_response", "assistant", r, created_dt, created_at_raw, messages)
                except Exception as e:
                    logging.exception("get_history: error normalizing record id=%r: %s", r.get("id") or "(no id)", e)

        # сортируем - переводим ISO строки обратно в datetime для корректного порядка,
        def _sort_key(m):
            ca = m.get("created_at") or ""
            if not ca:
                return datetime.min.replace(tzinfo=timezone.utc)
            try:
                return datetime.fromisoformat(ca)
            except Exception:
                return datetime.min.replace(tzinfo=timezone.utc)
        messages.sort(key=_sort_key)

        return JSONResponse(messages)


    @mixs_router.delete("/chat/history/{customer_id}")
    async def clear_history(request: Request, customer_id: str, agent_id: str = None, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = current_user.get("business_id")
        
        # Проверяем agent_id если передан
        if agent_id:
            rows = await db_conn.execute_query("""
                SELECT agent_id 
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id), fetch=True)
            if not rows:
                raise HTTPException(status_code=403, detail="Нет доступа к этому агенту")
            agent_id = str(rows[0]['agent_id'])
        else:
            agent_id = None

        # Удаляем из БД
        await delete_bot_customer_history(business_id, agent_id, customer_id)

        return JSONResponse({"status": "ok"})