# src/modules/bots/agent_tools.py

import os
import json
import time
import uuid
import logging
from uuid import UUID
from typing import Optional
from cryptography.fernet import Fernet
from qdrant_client import AsyncQdrantClient
from datetime import date, datetime, time as _time

from src.database.db_connection import db_conn
from src.modules.bots.agent_tools import _register_tool_use
from src.modules.base.utils.openai_client import OpenAIWrapper
from src.modules.qdrant.search_utils import search_and_fetch_db
from src.modules.qdrant.indexer import delete_points_for_source
from src.modules.clients.calendar.controllers.indexer_qdrant import _delete_task_from_qdrant, _index_task_to_qdrant

logging.getLogger().setLevel(logging.DEBUG)

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
FERNET_KEY = os.getenv("ENCRYPTION_KEY")
if not FERNET_KEY:
    raise RuntimeError("ENCRYPTION_KEY is not set")
fernet = Fernet(FERNET_KEY)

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
        
SCORE_THRESHOLD = float(os.getenv("QDRANT_MATCH_SCORE_THRESHOLD", "0.7"))

async def _find_task_id_via_qdrant(
    user_id: str,
    title: str | None,
    start_date: str | None,
    start_time: str | None,
    description: str | None,
    qdrant: AsyncQdrantClient,
    openai_wrapper: OpenAIWrapper
):
    try:
        logging.info("[QDRANT-FIND] user_id=%s title=%r start_date=%r start_time=%r", user_id, title, start_date, start_time)
        if not qdrant or not openai_wrapper:
            logging.info("[QDRANT-FIND] qdrant or openai_wrapper missing - skipping qdrant lookup")
            return None, []

        query_text = (title or "")
        if description:
            query_text += "\n\n" + description
        if start_date:
            query_text += f"\n\nДата: {start_date}"
        if start_time:
            query_text += f"\n\nВремя: {start_time}"

        logging.debug("[QDRANT-FIND] query_text=%s", query_text)

        hits = await search_and_fetch_db(
            qdrant = qdrant,
            openai_wrapper = openai_wrapper,
            db = db_conn,
            owner_id = str(user_id),
            query = query_text,
            topn = 6,
            allowed_source_types = ["calendar_task"]
        )

        logging.debug("[QDRANT-FIND] raw_hits_count=%d", len(hits))

        candidates = []
        best = None
        for h in hits:
            payload = h.get("payload") or {}
            src = payload.get("source_id") or h.get("id")
            score = float(h.get("score") or h.get("fused_score") or 0.0)
            dbrec = h.get("db") or {}
            title_hit = (dbrec.get("title") if isinstance(dbrec, dict) else None) or payload.get("title") or ""
            cand = {"source_id": src, "score": score, "title": title_hit, "db": dbrec}
            candidates.append(cand)
            if best is None or score > best["score"]:
                best = cand

        try:
            logging.debug("[QDRANT-FIND] candidates=%s", json.dumps(candidates, ensure_ascii=False, default=str))
        except Exception:
            logging.debug("[QDRANT-FIND] candidates (fallback)=%r", candidates)

        SECONDARY_THRESHOLD = float(os.getenv("QDRANT_SECONDARY_THRESHOLD", "0.55"))
        SCORE_GAP_MIN = float(os.getenv("QDRANT_SCORE_GAP_MIN", "0.15"))

        if not best or not best.get("source_id"):
            logging.info("[QDRANT-FIND] no best candidate")
            return None, candidates

        best_score = float(best.get("score", 0.0))
        second_score = 0.0
        if len(candidates) > 1:
            sorted_scores = sorted([c["score"] for c in candidates], reverse=True)
            second_score = float(sorted_scores[1]) if len(sorted_scores) > 1 else 0.0

        # 1) уверенный: выше основного порога
        if best_score >= SCORE_THRESHOLD:
            logging.info("[QDRANT-FIND] accepted by SCORE_THRESHOLD source_id=%s score=%.4f", best["source_id"], best_score)
            return str(best["source_id"]), candidates

        # 2) допуск по вторичному порогу + явный gap
        if best_score >= SECONDARY_THRESHOLD and (best_score - second_score) >= SCORE_GAP_MIN:
            logging.info("[QDRANT-FIND] accepted by SECONDARY_THRESHOLD+GAP source_id=%s score=%.4f gap=%.4f",
                best["source_id"], best_score, (best_score - second_score))
            return str(best["source_id"]), candidates

        # иначе - неуверенно
        logging.info("[QDRANT-FIND] no confident match (best_score=%s second_score=%s). returning candidates_count=%d",
            best_score, second_score, len(candidates))
        return None, candidates
    except Exception:
        logging.exception("_find_task_id_via_qdrant failed")
        return None, []


async def calendar_list(
    business_id: str | UUID,
    project_id: str | None = None,
    start_date: str | None = None, 
    end_date: str | None = None,
    limit: int = 100,
    last_tools_used: Optional[list] = None,
) -> dict:
    """Возвращает список записей календаря для business_id.
    Параметры фильтра:
      - start_date, end_date: если заданы — фильтрация по start_date (inclusive)
      - limit: максимум результатов

    Возвращает: {"ok": True, "items": [ {task_id,title,description,start_date,start_time,end_date,end_time,status}, ... ]}
    """
    try:
        user_id = _normalize_uuid(business_id)
        if not user_id:
            return {"ok": False, "error": "invalid_business_or_project_id"}

        # Парсим даты
        parsed_start = _parse_date(start_date) if start_date is not None else None
        parsed_end = _parse_date(end_date) if end_date is not None else None

        # Собираем SQL динамически
        sql = """
            SELECT task_id, title, description, 
                start_date, start_time, end_date, end_time, status, created_at, updated_at
            FROM mxr.calendar
            WHERE user_id = $1 AND role = $2
        """
        params = [user_id, "business"]
        idx = 3

        if parsed_start and parsed_end:
            sql += f" AND start_date BETWEEN ${idx} AND ${idx+1}"
            params.extend([parsed_start, parsed_end])
            idx += 2
        elif parsed_start:
            sql += f" AND start_date >= ${idx}"
            params.append(parsed_start)
            idx += 1
        elif parsed_end:
            sql += f" AND start_date <= ${idx}"
            params.append(parsed_end)
            idx += 1

        sql += " ORDER BY start_date ASC, start_time ASC"
        sql += f" LIMIT ${idx}"
        params.append(int(limit))

        rows = await db_conn.execute_query(sql, params=tuple(params), fetch=True)

        items = []
        if rows:
            for r in rows:
                items.append({
                    "task_id": str(r.get("task_id")),
                    "title": r.get("title"),
                    "description": r.get("description"),
                    "start_date": (r.get("start_date").isoformat() if r.get("start_date") else None),
                    "start_time": (r.get("start_time").strftime("%H:%M") if r.get("start_time") else None),
                    "end_date": (r.get("end_date").isoformat() if r.get("end_date") else None),
                    "end_time": (r.get("end_time").strftime("%H:%M") if r.get("end_time") else None),
                    "status": r.get("status"),
                    "created_at": (r.get("created_at").isoformat() if r.get("created_at") else None),
                    "updated_at": (r.get("updated_at").isoformat() if r.get("updated_at") else None),
                })

        try:
            if last_tools_used is not None:
                _register_tool_use(last_tools_used, {"id": f"cal_list_{int(time.time())}", "tool": "calendar_list", "title": f"list {len(items)}", "text": f"start={start_date} end={end_date} limit={limit}"})
        except Exception:
            logging.exception("failed to register calendar_list use")

        return {"ok": True, "items": items}
    except Exception:
        logging.exception("calendar_list unexpected error")
        return {"ok": False, "error": "unexpected"}


async def calendar_create(
    business_id: str| UUID,
    project_id: str | None, 
    title: str, 
    start_date: str, 
    start_time: str,
    end_date: str | None = None, 
    end_time: str | None = None, 
    description: str | None = None,
    last_tools_used: Optional[list] = None,
    qdrant = None,
    openai_wrapper = None,
    mcp_rag = None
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
    user_id = norm_business_id or norm_project_id
    if user_id is None:
        err = "Invalid or missing business_id/project_id (expected UUID)."
        logging.error("[Calendar-Create] %s -- incoming business_id=%r project_id=%r", err, business_id, project_id)
        try:
            if last_tools_used is not None:
                _register_tool_use(last_tools_used, {"id": f"cal_err_{int(time.time())}", "tool": "Calendar-Create", "title": title, "text": err})
        except Exception:
            logging.exception("failed to register calendar_create use (error case)")
        return {"ok": False, "error": err}
    
    # parse dates
    parsed_start_date = _parse_date(start_date)
    parsed_end_date = _parse_date(end_date) if end_date is not None else None

    # parse times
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
        # Сохраняем в БД
        rows = await db_conn.execute_query("""
            INSERT INTO mxr.calendar (
                user_id, role, task_id, title, description, 
                start_date, end_date, start_time, end_time, status
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) 
            RETURNING *;
        """, params=(user_id, role, task_id, title, description, 
            parsed_start_date, parsed_end_date, parsed_start_time, parsed_end_time, "scheduled"), fetch=True)
        rec = rows[0] if rows else {}
    except Exception as e:
        logging.exception("Calendar-Create failed")
        return {"ok": False, "error": "db_insert_failed", "detail": str(e)}

    if qdrant and openai_wrapper:
        try:
            # Индексируем в Qdrant
            await _index_task_to_qdrant(
                request = None, 
                user_id = user_id, 
                task_id = task_id, 
                title = title, 
                description = description,  
                qdrant = qdrant, 
                openai_wrapper = openai_wrapper
            )
        except Exception as e:
            logging.exception("calendar create: qdrant index failed for %s", task_id)
            return {"ok": False, "error": "qdrant_failed", "detail": str(e)}
    else:
        logging.info("skip qdrant index: missing injected qdrant/openai_wrapper")

    try:
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"cal_{int(time.time())}", "tool": "calendar_create", "title": title, "text": f"{start_date} {start_time}"})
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
    last_tools_used: Optional[list] = None,
    qdrant = None,
    openai_wrapper = None,
    mcp_rag = None
) -> dict:
    """Удаляет задачу. Перед удалением выполняет поиск в Qdrant, чтобы подтвердить task_id.
    Поведение:
        - если task_id передан: проверяет, что Qdrant возвращает hit с payload.source_id == task_id при поиске по title/description.
        - если task_id не передан: ищет task_id в БД по title+start_date+start_time, потом подтверждает через Qdrant.
    Возвращает {"ok": True, "task_id": "..."} или {"ok": False, "error": "...", ...}
    """
    logging.info(f"[Calendar-Delete] called business_id=%r project_id=%r task_id=%r title=%r start=%r %r",
        business_id, project_id, task_id, title, start_date, start_time
    )

    try:
        # Нормализуем id
        norm_business_id = _normalize_uuid(business_id)
        user_id = norm_business_id
        if not user_id:
            return {"ok": False, "error": "invalid_business_or_project_id"}

        role = "business"

        # Если task_id нет, попробуем найти через Qdran
        if not task_id:
            if not title and not (start_date and start_time):
                logging.warning("[Calendar-Delete] missing title/start_date/start_time and no task_id")
                return {"ok": False, "error": "task_id_required_or_title_start_date_start_time"}
            
            # Try Qdrant
            logging.info("[Calendar-Delete] attempting qdrant lookup for title=%r date=%r time=%r", title, start_date, start_time)
            found_task_id, candidates = await _find_task_id_via_qdrant(user_id, title, start_date, start_time, None, qdrant, openai_wrapper)
            logging.debug("[Calendar-Delete] qdrant find result found_task_id=%r candidates_count=%d", found_task_id, len(candidates))
            if found_task_id:
                task_id = found_task_id
                logging.info("[Calendar-Delete] resolved task_id via Qdrant: %s", task_id)
            else:
                if qdrant and openai_wrapper and candidates:
                    logging.info("[Calendar-Delete] returning qdrant candidates (no confident match)")
                    return {"ok": False, "error": "candidates", "candidates": candidates}

        logging.info("[Calendar-Delete] proceeding to delete task_id=%s for user_id=%s", task_id, user_id)

        try:
            # Удаляем из БД
            res = await db_conn.execute_query("""
                DELETE FROM mxr.calendar
                WHERE task_id = $1 AND user_id = $2 AND role = $3
                RETURNING task_id;
            """, params=(task_id, user_id, role), fetch=True)
            logging.debug("[Calendar-Delete] db delete result=%r", res)
        except Exception as e:
            logging.exception("[Calendar-Delete] db_delete_failed")
            return {"ok": False, "error": "db_delete_failed", "detail": str(e)}
        if not res:
            logging.info("[Calendar-Delete] delete returned no rows - not_found task_id=%s", task_id)
            return {"ok": False, "error": "not_found"}

        try:
            try:
                # Удаляем индексацию из Qdrant
                await _delete_task_from_qdrant(
                    request = None, 
                    user_id = user_id, 
                    task_id = str(task_id), 
                    qdrant = qdrant
                )
            except Exception:
                if qdrant:
                    await delete_points_for_source(
                        qdrant = qdrant, 
                        collection = os.getenv("QDRANT_COLLECTION", "knowledge"), 
                        owner_id = str(user_id), 
                        source_id = str(task_id)
                    )
        except Exception:
            logging.exception("[Calendar-Delete] qdrant cleanup failed for %s", task_id)

        try:
            if last_tools_used is not None:
                _register_tool_use(last_tools_used, {"id": f"cal_del_{int(time.time())}", "tool": "calendar_delete", "title": f"delete {task_id}", "text": f"task_id={task_id}"})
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
    status: str | None = None,
    last_tools_used: Optional[list] = None,
    qdrant = None,
    openai_wrapper = None,
    mcp_rag = None
) -> dict:
    """Обновляет задачу. Поддерживается частичное обновление любых полей (title/description/start/end/status).
    Поведение:
        - Если task_id передан: загружаем текущую запись и обновляем только те поля, которые были переданы (остальные остаются без изменений).
        - Если task_id не передан: пытаемся разрешить его через Qdrant, иначе — точный поиск в БД по title+start_date+start_time.
    Возвращает {"ok": True, "task": {...}} или {"ok": False, "error": "..."}.
    """
    logging.info(f"[Calendar-Update] called business_id=%r project_id=%r task_id=%r title=%r start=%r %r",
        business_id, project_id, task_id, title, start_date, start_time
    )

    try:
        # Нормализуем id
        user_id = _normalize_uuid(business_id)
        if not user_id:
            return {"ok": False, "error": "invalid_business_or_project_id"}

        role = "business"

        # Если передан task_id - загружаем текущую запись
        db_title = db_desc = None
        db_start_date = db_end_date = None
        db_start_time = db_end_time = None
        db_status = None

        if task_id:
            try:
                rows = await db_conn.execute_query("""
                    SELECT task_id, title, description, start_date, end_date, start_time, end_time, status
                    FROM mxr.calendar
                    WHERE task_id = $1 AND user_id = $2 AND role = $3
                    LIMIT 1;
                """, params=(task_id, user_id, role), fetch=True)
                if not rows:
                    return {"ok": False, "error": "not_found"}
                row = rows[0]
                db_title = row.get("title")
                db_desc = row.get("description")
                db_start_date = row.get("start_date")
                db_end_date = row.get("end_date")
                db_start_time = row.get("start_time")
                db_end_time = row.get("end_time")
                db_status = row.get("status")
            except Exception as e:
                logging.exception("[Calendar-Update] db_lookup_failed for provided task_id")
                return {"ok": False, "error": "db_lookup_failed", "detail": str(e)}
        else:
            if not title:
                return {"ok": False, "error": "title_required"}
            if not start_date or not start_time:
                return {"ok": False, "error": "start_date_and_time_required"}

        # Парсим входные даты/времена **только если они переданы**; иначе будем использовать текущие значения из БД
        parsed_start_date = _parse_date(start_date) if start_date is not None else (db_start_date if db_start_date is not None else None)
        parsed_end_date = _parse_date(end_date) if end_date is not None else (db_end_date if db_end_date is not None else None)
        parsed_start_time = _parse_time(start_time) if start_time is not None else (db_start_time if db_start_time is not None else None)
        parsed_end_time = _parse_time(end_time) if end_time is not None else (db_end_time if db_end_time is not None else None)

        # Валидация - если пользователь передал некорректный формат, вернуть ошибку
        if start_date is not None and parsed_start_date is None:
            err = f"Invalid start_date format: {start_date!r}. Expected YYYY-MM-DD or DD-MM-YYYY."
            logging.error("[Calendar-Update] %s", err)
            return {"ok": False, "error": err}
        if start_time is not None and parsed_start_time is None:
            err = f"Invalid start_time format: {start_time!r}. Expected HH:MM."
            logging.error("[Calendar-Update] %s", err)
            return {"ok": False, "error": err}
        if end_date is not None and parsed_end_date is None:
            err = f"Invalid end_date format: {end_date!r}."
            logging.error("[Calendar-Update] %s", err)
            return {"ok": False, "error": err}
        if end_time is not None and parsed_end_time is None:
            err = f"Invalid end_time format: {end_time!r}."
            logging.error("[Calendar-Update] %s", err)
            return {"ok": False, "error": err}

        found_via_qdrant = False

        # Если нет task_id - пробуем разрешить через Qdrant
        if not task_id:
            logging.info("[Calendar-Update] attempting qdrant lookup for title=%r date=%r time=%r", title, start_date, start_time)
            found_task_id, candidates = await _find_task_id_via_qdrant(user_id, title, start_date, start_time, description, qdrant, openai_wrapper)
            if found_task_id:
                task_id = found_task_id
                found_via_qdrant = True
                logging.info("[Calendar-Update] resolved task_id via Qdrant: %s", task_id)

                # Подтверждаем существование в БД по task_id и подгружаем текущие поля
                try:
                    rows = await db_conn.execute_query("""
                        SELECT task_id, title, description, start_date, end_date, start_time, end_time, status
                        FROM mxr.calendar
                        WHERE task_id = $1 AND user_id = $2 AND role = $3
                        LIMIT 1;
                    """, params=(task_id, user_id, role), fetch=True)
                    if not rows:
                        logging.warning("[Calendar-Update] qdrant returned id %s but no DB row found", task_id)
                        return {"ok": False, "error": "not_found", "detail": "qdrant_returned_id_but_db_missing"}
                    row = rows[0]
                    db_title = row.get("title")
                    db_desc = row.get("description")

                    # если пользователь не передал новые даты/время - использовать текущее
                    if start_date is None:
                        parsed_start_date = row.get("start_date")
                    if start_time is None:
                        parsed_start_time = row.get("start_time")
                    if end_date is None:
                        parsed_end_date = row.get("end_date")
                    if end_time is None:
                        parsed_end_time = row.get("end_time")
                    db_status = row.get("status")
                except Exception as e:
                    logging.exception("[Calendar-Update] db_lookup_failed after qdrant resolution")
                    return {"ok": False, "error": "db_lookup_failed", "detail": str(e)}
            else:
                # если Qdrant вернул кандидатов - возвращаем их
                if qdrant and openai_wrapper and candidates:
                    logging.info("[Calendar-Update] returning qdrant candidates (no confident match)")
                    return {"ok": False, "error": "candidates", "candidates": candidates}

                # fallback: точный поиск в БД по title + date + time
                try:
                    rows = await db_conn.execute_query("""
                        SELECT task_id, title, description, start_date, end_date, start_time, end_time, status
                        FROM mxr.calendar
                        WHERE user_id = $1 AND role = $2 
                            AND title = $3 AND start_date = $4 AND start_time = $5
                        ORDER BY created_at 
                        LIMIT 1;
                    """, params=(user_id, role, title, parsed_start_date, parsed_start_time), fetch=True)
                    if not rows:
                        logging.info("[Calendar-Update] exact DB lookup returned no rows for title=%r date=%r time=%r", title, parsed_start_date, parsed_start_time)
                        return {"ok": False, "error": "not_found"}
                    row = rows[0]
                    task_id = str(row.get("task_id"))
                    db_title = row.get("title")
                    db_desc = row.get("description")
                    
                    # ensure we have current date/time if user didn't pass them
                    if start_date is None:
                        parsed_start_date = row.get("start_date")
                    if start_time is None:
                        parsed_start_time = row.get("start_time")
                    parsed_end_date = row.get("end_date")
                    parsed_end_time = row.get("end_time")
                    db_status = row.get("status")
                except Exception as e:
                    logging.exception("[Calendar-Update] fallback DB lookup failed")
                    return {"ok": False, "error": "db_lookup_failed", "detail": str(e)}

        if not task_id:
            return {"ok": False, "error": "task_id_resolution_failed"}

        # Подтверждение через Qdrant: поиск по существующему title / description
        try:
            if qdrant and openai_wrapper:
                if not found_via_qdrant:
                    query_text = (db_title or "") + ("\n\n" + (db_desc or "") if db_desc else "")
                    hits = await search_and_fetch_db(
                        qdrant = qdrant,
                        openai_wrapper = openai_wrapper,
                        db = db_conn,
                        owner_id = str(user_id),
                        query = query_text,
                        topn = 6,
                        allowed_source_types = ["calendar_task"],
                        payload_filters = {
                            "calendar_start_date": parsed_start_date.isoformat() if parsed_start_date else None,
                            "calendar_start_time": parsed_start_time.strftime("%H:%M") if parsed_start_time else None
                        }
                    )
                    matched = [h for h in hits if (h.get("payload") or {}).get("source_id") == str(task_id)]
                    if not matched:
                        candidates = [((h.get("payload") or {}).get("source_id"), h.get("score")) for h in hits]
                        return {"ok": False, "error": "qdrant_mismatch", "candidates": candidates}
            else:
                logging.info("[Calendar-Update] qdrant or openai_wrapper missing - skipping qdrant confirmation")
        except Exception:
            logging.exception("[Calendar-Update] qdrant confirmation failed - aborting")
            return {"ok": False, "error": "qdrant_confirmation_failed"}

        # Собираем новые значения: если значение передано - используем его, иначе берем из БД
        new_title = title if title is not None else db_title
        new_description = description if description is not None else db_desc
        new_start_date = parsed_start_date
        new_start_time = parsed_start_time
        new_end_date = parsed_end_date
        new_end_time = parsed_end_time
        new_status = status if status is not None else db_status

        try:
            # Выполняем обновление в БД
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
            """, params=(new_title, new_description, new_start_date, new_end_date,
                new_start_time, new_end_time, new_status, task_id, user_id, role), fetch=True)
        except Exception as e:
            logging.exception("[Calendar-Update] db_update_failed")
            return {"ok": False, "error": "db_update_failed", "detail": str(e)}
        if not result:
            return {"ok": False, "error": "not_found"}

        rec = dict(result[0])

        # Обновление индекса в Qdrant - удаляем старую точку и индексируем новую версию
        try:
            try:
                await _delete_task_from_qdrant(
                    request = None, 
                    user_id = user_id, 
                    task_id = str(task_id), 
                    qdrant = qdrant
                )
            except Exception:
                if qdrant:
                    await delete_points_for_source(
                        qdrant = qdrant, 
                        collection = os.getenv("QDRANT_COLLECTION", "knowledge"), 
                        owner_id = str(user_id), 
                        source_id = str(task_id)
                    )
            if qdrant and openai_wrapper:
                try:
                    await _index_task_to_qdrant(
                        request = None,
                        user_id = str(user_id),
                        task_id = str(task_id),
                        title = new_title,
                        description = new_description,
                        qdrant = qdrant,
                        openai_wrapper = openai_wrapper
                    )
                except Exception:
                    logging.exception("[Calendar-Update] qdrant reindex failed for %s", task_id)
        except Exception:
            logging.exception("[Calendar-Update] qdrant cleanup/reindex unexpected error for %s", task_id)

        try:
            if last_tools_used is not None:
                _register_tool_use(last_tools_used, {"id": f"cal_upd_{int(time.time())}", "tool": "calendar_update", "title": rec.get("title", ""), "text": f"task_id={task_id}"})
        except Exception:
            logging.exception("failed to register calendar_update use")

        return {"ok": True, "task": rec}
    except Exception:
        logging.exception("calendar_update unexpected error")
        return {"ok": False, "error": "unexpected"}
