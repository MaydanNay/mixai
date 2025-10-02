# src/modules/bots/agent_tools.py

import os
import json
import time
import uuid
import base64
import httpx
import logging
from uuid import UUID
from typing import Optional
from email.mime.text import MIMEText
from cryptography.fernet import Fernet
from datetime import date, datetime, time as _time

from src.database.db_connection import db_conn
from src.modules.qdrant.search_utils import search_and_fetch_db


GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
FERNET_KEY = os.getenv("ENCRYPTION_KEY")
if not FERNET_KEY:
    raise RuntimeError("ENCRYPTION_KEY is not set")
fernet = Fernet(FERNET_KEY)


# Отправить письмо gmail
async def send_email(
    business_id: str,
    to: str,
    subject: str,
    body: str,
    html: bool = False,
    last_tools_used: Optional[list] = None
) -> dict:
    """Отправляет письмо через Gmail аккаунт, связанный с business_id.
    Возвращает dict { ok: bool, info: ... }
    """
    # Извлкаем OAuth из БД
    rows = await db_conn.execute_query("""
        SELECT provider_user_id, access_token, refresh_token, token_expires_at 
        FROM auth.oauth_accounts 
        WHERE user_id = $1 AND provider = 'gmail' 
        LIMIT 1
    """, params=(str(business_id,),), fetch=True)
    if not rows:
        return {"ok": False, "error": "no_gmail_account"}
    
    r = rows[0]
    provider_email = r.get("provider_user_id") or "me"
    enc_access = r.get("access_token")
    enc_refresh = r.get("refresh_token")

    access_token = None
    try:
        if enc_access:
            access_token = fernet.decrypt(enc_access.encode()).decode()
    except Exception:
        access_token = None

    # Если токен отсутствует / просрочен - использовать refresh_token
    if not access_token and enc_refresh:
        try:
            refresh_token = fernet.decrypt(enc_refresh.encode()).decode()
            async with httpx.AsyncClient() as client:
                resp = await client.post(GOOGLE_TOKEN_URL, data={
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token
                }, headers={"Accept":"application/json"}, timeout=15.0)
                resp.raise_for_status()
                td = resp.json()
                access_token = td.get("access_token")
                expires_in = int(td.get("expires_in", 3600))
                try:
                    enc_new = fernet.encrypt(access_token.encode()).decode()
                    await db_conn.execute_query("""
                        UPDATE auth.oauth_accounts 
                            SET access_token = $1, 
                                token_expires_at = now() + ($2 || 'seconds')::interval 
                        WHERE user_id = $3 AND provider='gmail'
                    """, params=(enc_new, str(expires_in), str(business_id)))
                except Exception:
                    pass
        except Exception as e:
            return {"ok": False, "error": "refresh_failed", "detail": str(e)}

    if not access_token:
        return {"ok": False, "error": "no_access_token"}

    # 3) сформировать raw письмо
    msg = MIMEText(body, 'html' if html else 'plain', 'utf-8')
    msg['To'] = to
    msg['From'] = provider_email
    msg['Subject'] = subject
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()

    # 4) отправить через Gmail API
    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={"Authorization": f"Bearer {access_token}", "Accept":"application/json"},
                json={"raw": raw},
                timeout=20.0
            )
            r.raise_for_status()
            j = r.json()
            if last_tools_used is not None:
                _register_tool_use(last_tools_used, {"id": f"send_email_{int(time.time())}", "tool": "Send-Email", "title": subject, "text": f"to={to}"})
            return {"ok": True, "message_id": j.get("id"), "response": j}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "gmail_send_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


def _parse_date(val: str) -> date | None:
    if val is None:
        return None
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except Exception:
        pass
    for fmt in ("%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            pass
    try:
        d = datetime.fromisoformat(s)
        return d.date()
    except Exception:
        pass
    return None

def _parse_time(val: str) -> _time | None:
    if val is None:
        return None
    if isinstance(val, _time):
        return val
    s = str(val).strip()
    if not s:
        return None
    try:
        return _time.fromisoformat(s)
    except Exception:
        pass
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).time()
        except Exception:
            pass
    return None

def _normalize_uuid(val):
    """Функция-утилита для 
    проверки/приведения uuid-like значения
"""
    if val is None:
        return None
    if isinstance(val, uuid.UUID):
        return str(val)
    s = str(val).strip()
    if not s:
        return None
    try:
        return str(uuid.UUID(s))
    except Exception:
        try:
            import re
            m = re.search(r"[0-9a-fA-F\-]{32,36}", s)
            if m:
                return str(uuid.UUID(m.group(0)))
        except Exception:
            pass
        return None
        
# helper
def _register_tool_use(last_tools_used: list, info: dict):
    try:
        entry = {
            "id": str(info.get("id")) if isinstance(info, dict) and info.get("id") is not None else f"tool_{len(last_tools_used)+1}",
            "tool": info.get("tool") if isinstance(info, dict) else str(info),
            "title": info.get("title", "") if isinstance(info, dict) else "",
            "text": info.get("text", "") if isinstance(info, dict) else ""
        }
        last_tools_used.append(entry)
        if len(last_tools_used) > 20:
            del last_tools_used[:-20]
    except Exception:
        logging.exception("_register_tool_use failed")

        
# ---- Knowledge-Retriever tool ----
async def knowledge_retriever(
    business_id: str | UUID, 
    query: str, 
    k: int = 5, 
    selected_ids: Optional[str] = None,
    last_tools_used: Optional[list] = None,
    qdrant = None,
    openai_wrapper = None, 
    mcp_rag = None
) -> str:
    logging.info(f"[Knowledge-Retriever] query={query!r} k={k} selected_ids={selected_ids!r}")
    
    # Нормализация selected_ids
    allowed = None
    if selected_ids:
        if isinstance(selected_ids, (list, tuple)):
            allowed = [str(x) for x in selected_ids]
        else:
            try:
                allowed = json.loads(selected_ids)
                if not isinstance(allowed, (list, tuple)):
                    allowed = [str(allowed)]
                else:
                    allowed = [str(x) for x in allowed]
            except Exception:
                allowed = [s.strip() for s in str(selected_ids).split(",") if s.strip()]

    # 1) Try MCP server first (preferred)
    try:
        if mcp_rag:
            logging.info(f"=== Используем MCP RAG ===")
            try:
                params = {"business_id": str(business_id), "query": query, "k": int(k)}
                if allowed:
                    params["selected_ids"] = allowed

                res = await mcp_rag.call_tool("Knowledge-Retriever", params)
                text = res.content[0].text if res and res.content else None
                if text:
                    try:
                        parsed = json.loads(text)
                        return json.dumps(parsed, ensure_ascii=False)
                    except Exception:
                        return json.dumps({"ok": True, "sources": [], "text": text}, ensure_ascii=False)
            except Exception:
                logging.exception("[Knowledge-Retriever] MCP call failed, falling back to local search")
    except Exception:
        logging.exception("[Knowledge-Retriever] MCP block failed")

    # 2) Fallback to local qdrant search
    try:
        if not qdrant or not openai_wrapper:
            logging.warning("[Knowledge-Retriever] missing qdrant or openai_wrapper: qdrant=%r openai_wrapper=%r", bool(qdrant), bool(openai_wrapper))
            chunks = []
        else:
            raw_hits = await search_and_fetch_db(
                qdrant = qdrant,
                openai_wrapper = openai_wrapper,
                db = db_conn,
                owner_id = str(business_id),
                query = query,
                allowed_source_ids = allowed,
                topn = int(k)
            )
            logging.info(f"[Knowledge-Retriever] raw_hits count={len(raw_hits)}")
            
            chunks = []
            for h in raw_hits:
                payload = h.get("payload") or {}
                dbrec = h.get("db")
                preview = h.get("text_preview") or (payload.get("text_preview") or "")
                title = ""
                if isinstance(dbrec, dict):
                    title = dbrec.get("title") or ""
                    title = title or payload.get("title") or ""

                chunks.append({
                    "source_id": payload.get("source_id") or h.get("id"),
                    "title": title,
                    "text": preview,
                    "score": float(h["score"]) if h.get("score") is not None else None,
                    "payload": payload,
                    "db": dbrec
                })
    except Exception:
        logging.exception("[Knowledge-Retriever] search failed")
        chunks = []

    try:
        if last_tools_used is not None:
            summary = {"id": f"kr_{int(time.time())}", "tool": "Knowledge-Retriever", "title": "Knowledge-Retriever", "text": f"query={query!r} k={k}"}
            _register_tool_use(last_tools_used, summary)
    except Exception:
        logging.exception("failed to register knowledge_retriever use")

    return json.dumps({"ok": True, "sources": chunks}, ensure_ascii=False)


async def project_tools(
    business_id: str | UUID, 
    project_id: Optional[str] = None,
    last_tools_used: Optional[list] = None
) -> str:
    tools_list = []
    try:
        pid = project_id or None
        if pid:
            rows = await db_conn.execute_query("""
                SELECT meta 
                FROM bots.projects 
                WHERE business_id = $1 AND project_id = $2 
                LIMIT 1
            """, params=(business_id, str(pid)), fetch=True)
            if rows:
                meta = rows[0].get("meta") or {}
                if isinstance(meta, str):
                    try:
                        meta = json.loads(meta)
                    except Exception:
                        meta = {}
                ptools = meta.get("tools") or []
                if isinstance(ptools, str):
                    try:
                        ptools = json.loads(ptools)
                    except Exception:
                        ptools = [ptools] if ptools else []
                tools_list = ptools
    except Exception:
        logging.exception("[Project-Tools] failed to read DB")
        tools_list = []

    # register call (stub)
    try:
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"projtools_{int(time.time())}", "tool": "Project-Tools", "title": "Project Tools", "text": json.dumps(tools_list, ensure_ascii=False)})
    except Exception:
        logging.exception("failed to register project_tools use")

    return json.dumps({"ok": True, "tools": tools_list}, ensure_ascii=False)


async def calendar_create(
    business_id: str| UUID,
    project_id: str | None, 
    title: str, 
    start_date: str, 
    start_time: str,
    end_date: str | None = None, 
    end_time: str | None = None, 
    description: str | None = None,
    last_tools_used: Optional[list] = None
) -> dict:
    """Создаёт событие в календаре. 
    Возвращает JSON: {ok: bool, task_id: str, title: str, start: str}
    """
    logging.info("[Calendar-Create] called with business_id=%r project_id=%r title=%r start=%r %r",
        business_id, project_id, title, start_date, start_time
    )

    # Нормализуем id
    norm_project_id = _normalize_uuid(project_id)
    norm_business_id = _normalize_uuid(business_id)
    user_id = norm_project_id or norm_business_id
    if user_id is None:
        err = "Invalid or missing business_id/project_id (expected UUID)."
        logging.error("[Calendar-Create] %s -- incoming business_id=%r project_id=%r", err, business_id, project_id)
        try:
            if last_tools_used is not None:
                _register_tool_use(last_tools_used, {"id": f"cal_err_{int(time.time())}", "tool": "Calendar-Create", "title": title, "text": err})
        except Exception:
            logging.exception("failed to register calendar_create use (error case)")
        return {"ok": False, "error": err}
    
    # parse dates/times
    parsed_start_date = _parse_date(start_date)
    parsed_end_date = _parse_date(end_date) if end_date is not None else None
    parsed_start_time = _parse_time(start_time)
    parsed_end_time = _parse_time(end_time) if end_time is not None else None

    if parsed_start_date is None:
        err = f"Invalid start_date format: {start_date!r}. Expected YYYY-MM-DD or DD-MM-YYYY."
        logging.error("[Calendar-Create] %s", err)
        return {"ok": False, "error": err}
    if parsed_start_time is None:
        err = f"Invalid start_time format: {start_time!r}. Expected HH:MM."
        logging.error("[Calendar-Create] %s", err)
        return {"ok": False, "error": err}

    if end_date and parsed_end_date is None:
        err = f"Invalid end_date format: {end_date!r}."
        logging.error("[Calendar-Create] %s", err)
        return {"ok": False, "error": err}
    if end_time and parsed_end_time is None:
        err = f"Invalid end_time format: {end_time!r}."
        logging.error("[Calendar-Create] %s", err)
        return {"ok": False, "error": err}

    role = "business"
    task_id = str(uuid.uuid4())
    try:
        rows = await db_conn.execute_query("""
            INSERT INTO mxr.calendar (
                user_id, role, task_id, title, description, 
                start_date, end_date, start_time, end_time, status
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) 
            RETURNING *;
        """, params=(user_id, role, task_id, title, description, 
            parsed_start_date, parsed_end_date, parsed_start_time, parsed_end_time, "scheduled"), fetch=True)
        rec = rows[0] if rows else {}
    except Exception:
        logging.exception("Calendar-Create failed")
        raise

    try:
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"cal_{int(time.time())}", "tool": "Calendar-Create", "title": title, "text": f"{start_date} {start_time}"})
    except Exception:
        logging.exception("failed to register calendar_create use")

    return {"ok": True, "task_id": str(rec.get("task_id")), "title": title, "start": f"{start_date} {start_time}"}



async def calendar_delete(
    business_id: str | UUID,
    project_id: str | None = None,
    task_id: str | None = None,
    title: str | None = None,
    start_date: str | None = None,
    start_time: str | None = None,
    last_tools_used: Optional[list] = None
) -> dict:
    """Удаляет задачу. Если task_id не передан - пытается найти задачу по title+start_date+start_time.
    Возвращает {"ok": True, "task_id": "..."} или {"ok": False, "error": "..."}.
    """
    logging.info(f"=== task_id (1): {task_id} ===")

    try:
        # Нормализуем id
        norm_project_id = _normalize_uuid(project_id)
        norm_business_id = _normalize_uuid(business_id)
        user_id = norm_project_id or norm_business_id
        if not user_id:
            return {"ok": False, "error": "invalid_business_or_project_id"}

        role = "business"

        # parse dates/times
        parsed_start_date = _parse_date(start_date)
        parsed_start_time = _parse_time(start_time)
        if parsed_start_date is None:
            err = f"Invalid start_date format: {start_date!r}. Expected YYYY-MM-DD or DD-MM-YYYY."
            logging.error("[Calendar-Create] %s", err)
            return {"ok": False, "error": err}
        if parsed_start_time is None:
            err = f"Invalid start_time format: {start_time!r}. Expected HH:MM."
            logging.error("[Calendar-Create] %s", err)
            return {"ok": False, "error": err}

        # Если task_id не указан, ищем по полям
        if not task_id:
            if not (title and start_date and start_time):
                return {"ok": False, "error": "task_id_required_or_title_start_date_start_time"}
            try:
                rows = await db_conn.execute_query("""
                    SELECT task_id 
                    FROM mxr.calendar
                    WHERE user_id = $1 
                        AND role = $2 
                        AND title = $3 
                        AND start_date = $4 
                        AND start_time = $5
                    ORDER BY created_at 
                    LIMIT 1;
                """, params=(user_id, role, title, parsed_start_date, parsed_start_time), fetch=True)
                if not rows:
                    return {"ok": False, "error": "not_found"}
                task_id = str(rows[0].get("task_id"))
            except Exception as e:
                return {"ok": False, "error": "db_lookup_failed", "detail": str(e)}

        logging.info(f"=== task_id (2): {task_id} ===")

        try:
            # Удаляем данные в БД
            res = await db_conn.execute_query("""
                DELETE FROM mxr.calendar
                WHERE task_id = $1 AND user_id = $2 AND role = $3
                RETURNING task_id;
            """, params=(task_id, user_id, role), fetch=True)
        except Exception as e:
            return {"ok": False, "error": "db_delete_failed", "detail": str(e)}
        if not res:
            return {"ok": False, "error": "not_found"}

        # register tool use
        try:
            if last_tools_used is not None:
                _register_tool_use(last_tools_used, {"id": f"cal_del_{int(time.time())}", "tool": "Calendar-Delete", "title": f"delete {task_id}", "text": f"task_id={task_id}"})
        except Exception:
            logging.exception("failed to register calendar_delete use")

        return {"ok": True, "task_id": task_id}
    except Exception:
        logging.exception("calendar_delete unexpected error")
        return {"ok": False, "error": "unexpected"}


async def calendar_update(
    business_id: str | UUID,
    project_id: str | None = None,
    task_id: str | None = None,
    title: str = None,
    start_date: str = None,
    start_time: str = None,
    end_date: str | None = None,
    end_time: str | None = None,
    description: str | None = None,
    status: str | None = "none",
    last_tools_used: Optional[list] = None
) -> dict:
    """Обновляет задачу. Если task_id не передан - пытается найти задачу по title+start_date+start_time.
    Возвращает {"ok": True, "task": {...}} или {"ok": False, "error": "..."}.
    """
    logging.info(f"=== task_id (1): {task_id} ===")

    try:
        # Нормализуем id
        norm_project_id = _normalize_uuid(project_id)
        norm_business_id = _normalize_uuid(business_id)
        user_id = norm_project_id or norm_business_id
        if not user_id:
            return {"ok": False, "error": "invalid_business_or_project_id"}

        role = "business"

        # parse dates/times
        parsed_start_date = _parse_date(start_date)
        parsed_start_time = _parse_time(start_time)
        if parsed_start_date is None:
            err = f"Invalid start_date format: {start_date!r}. Expected YYYY-MM-DD or DD-MM-YYYY."
            logging.error("[Calendar-Create] %s", err)
            return {"ok": False, "error": err}
        if parsed_start_time is None:
            err = f"Invalid start_time format: {start_time!r}. Expected HH:MM."
            logging.error("[Calendar-Create] %s", err)
            return {"ok": False, "error": err}

        # Если нет task_id, ищем запись по ключевым полям
        if not task_id:
            if not (title and start_date and start_time):
                return {"ok": False, "error": "task_id_required_or_title_start_date_start_time"}
            try:
                rows = await db_conn.execute_query("""
                    SELECT task_id 
                    FROM mxr.calendar
                    WHERE user_id = $1 
                        AND role = $2 
                        AND title = $3 
                        AND start_date = $4 
                        AND start_time = $5
                    ORDER BY created_at 
                    LIMIT 1;
                """, params=(user_id, role, title, parsed_start_date, parsed_start_time), fetch=True)
                if not rows:
                    return {"ok": False, "error": "not_found"}
                task_id = str(rows[0].get("task_id"))
            except Exception as e:
                return {"ok": False, "error": "db_lookup_failed", "detail": str(e)}

        logging.info(f"=== task_id (2): {task_id} ===")

        try:
            # Обновляем данные в БД
            result = await db_conn.execute_query("""
                UPDATE mxr.calendar
                    SET title = $1, 
                        description = $2, 
                        start_date = $3, 
                        end_date = $4,
                        start_time = $5, 
                        end_time = $6, 
                        status = $7, 
                        updated_at = CURRENT_TIMESTAMP
                WHERE task_id = $8 AND user_id = $9 AND role = $10
                RETURNING *;
            """, params=(title, description, start_date, end_date, start_time, end_time, 
                status, task_id, user_id, role), fetch=True)
        except Exception as e:
            return {"ok": False, "error": "db_update_failed", "detail": str(e)}
        if not result:
            return {"ok": False, "error": "not_found"}

        rec = dict(result[0])

        # register tool use
        try:
            if last_tools_used is not None:
                _register_tool_use(last_tools_used, {"id": f"cal_upd_{int(time.time())}", "tool": "Calendar-Update", "title": rec.get("title", ""), "text": f"task_id={task_id}"})
        except Exception:
            logging.exception("failed to register calendar_update use")

        return {"ok": True, "task": rec}
    except Exception:
        logging.exception("calendar_update unexpected error")
        return {"ok": False, "error": "unexpected"}
