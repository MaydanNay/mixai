import json
import logging
from fastapi import HTTPException
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.database.db_queries_history import delete_bot_customer_history, get_bot_customer_messages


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


def chat_agent(mixs_router: APIRouter, templates):
    @mixs_router.get("/chat")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
        
        return templates.TemplateResponse("chat-agent.html", {
            "request": request, "business_id": business_id
        })


    @mixs_router.get("/chat/history/{customer_id}")
    async def get_history(
        request: Request, customer_id: str, agent_id: str = None, current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = current_user.get("business_id")
        if str(business_id) != str(customer_id):
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        
        # если пришёл agent_id — проверяем право владения
        if agent_id:
            row = await db_conn.execute_query("""
                SELECT agent_id FROM role.business_agents
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id))
            if not row:
                raise HTTPException(status_code=403, detail="Нет доступа к этому агенту")
        else:
            # fallback: брать главный агент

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

            # helper to append message item
            def _append(field, default_role):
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

            try:
                _append("customer_message", "user")
                _append("assistant_response", "assistant")
            except Exception as e:
                logging.exception("get_history: error normalizing record id=%r: %s", r.get("id") or "(no id)", e)

        # сортируем — переводим ISO строки обратно в datetime для корректного порядка,
        # пустые строки рассматриваем как самый ранний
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
        if str(business_id) != str(customer_id):
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        
        # # Получаем agent_id
        # result = await db_conn.execute_query("""
        #     SELECT agent_id FROM role.businesses 
        #     WHERE business_id = $1
        # """, params=(business_id,))
        # if not result or not result[0]["agent_id"]:
        #     raise HTTPException(status_code=404, detail="Agent not found")
        
        # agent_id = result[0]["agent_id"]

        # проверяем agent_id если передан
        if agent_id:
            row = await db_conn.execute_query("""
                SELECT agent_id FROM role.business_agents
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id))
            if not row or not row[0].get("agent_id"):
                raise HTTPException(status_code=403, detail="Нет доступа к этому агенту")
        else:
            result = await db_conn.execute_query("""SELECT agent_id FROM role.businesses WHERE business_id = $1""", params=(business_id,))
            if not result or not result[0].get("agent_id"):
                raise HTTPException(status_code=404, detail="Agent not found")
            agent_id = result[0]["agent_id"]

        # Удаляем из БД
        await delete_bot_customer_history(business_id, agent_id, customer_id)

        return JSONResponse({"status": "ok"})