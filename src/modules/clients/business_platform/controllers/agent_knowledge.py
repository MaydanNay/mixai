import json
import uuid
import logging
import datetime
from uuid import UUID
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

def serialize_record(rec):
    d = dict(rec)
    meta = d.get("metadata")
    if isinstance(meta, str):
        try:
            d["metadata"] = json.loads(meta)
        except Exception:
            d["metadata"] = meta

    # normalize common non-serializable types
    for k, v in list(d.items()):
        if isinstance(v, datetime.datetime):
            try:
                d[k] = v.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                d[k] = str(v)
        elif isinstance(v, UUID):
            d[k] = str(v)
        elif isinstance(v, (bytes, bytearray)):
            try:
                d[k] = v.decode()
            except Exception:
                d[k] = str(v)
    return d


async def _agent_belongs_to_business(business_id: str, agent_id: str) -> bool:
    try:
        rows = await db_conn.execute_query("""
            SELECT 1 FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
            LIMIT 1
        """, params=(business_id, agent_id), fetch=True)
        return bool(rows)
    except Exception:
        logging.exception("Failed checking agent belongs_to_business %s / %s", business_id, agent_id)
        return False


def agent_knowledge(agent_router: APIRouter, templates: Jinja2Templates):
    @agent_router.post("/business/agent/select")
    async def select_agent(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))
        agent_id = None

        # Определяем тип тела и парсим
        ct = (request.headers.get("content-type") or "").lower()
        try:
            if "application/json" in ct:
                body = await request.json()
                agent_id = body.get("agent_id")
            elif "application/x-www-form-urlencoded" in ct or "multipart/form-data" in ct:
                form = await request.form()
                agent_id = form.get("agent_id")
            else:
                raw = await request.body()
                if raw:
                    try:
                        parsed = json.loads(raw)
                        agent_id = parsed.get("agent_id")
                    except Exception:
                        from urllib.parse import parse_qs
                        try:
                            qs = parse_qs(raw.decode())
                            agent_id = qs.get("agent_id", [None])[0]
                        except Exception:
                            agent_id = None
        except Exception:
            logging.exception("Failed to parse incoming body for /business/agent/select")
            agent_id = None
        if not agent_id:
            request.session["error"] = "agent_id missing"
            return RedirectResponse(url="/business/agents", status_code=303)

        # Проверяем принадлежность
        ok = await _agent_belongs_to_business(business_id, str(agent_id))
        if not ok:
            request.session["error"] = "Агент не найден или не принадлежит вашему бизнесу"
            return RedirectResponse(url="/business/agents", status_code=303)

        # Получаем необязательный параметр next из body (если body json)
        next_url = None
        try:
            # если body ранее распарсили в переменную body, reuse it
            if 'body' in locals() and isinstance(body, dict):
                next_url = body.get('next')
        except Exception:
            next_url = None

        # Cохраняем в сессии
        request.session['selected_agent_id'] = str(agent_id)

        redirect_target = next_url or "/business/agent/knowledge"

        is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
        if is_ajax:
            return JSONResponse({"ok": True, "redirect": redirect_target})
        return RedirectResponse(url=redirect_target, status_code=303)


    @agent_router.get("/business/agent/knowledge", response_class=HTMLResponse)
    async def get_agent_knowledge(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента - отдаём шаблон + agent_id для JS"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        
        # Попробуем взять agent_id из сессии
        agent_id = request.query_params.get('agent_id') or request.session.get('selected_agent_id')
        if agent_id:
            ok = await _agent_belongs_to_business(business_id, agent_id)
            if not ok:
                request.session.pop('selected_agent_id', None)
                agent_id = ""
            else:
                # сохранить в сессии для следующего раза
                request.session['selected_agent_id'] = agent_id
    
        # Подтянем имя агента
        agent_name = ""
        if agent_id:
            try:
                rows = await db_conn.execute_query("""
                    SELECT agent_name 
                    FROM bots.agent_configs
                    WHERE business_id = $1 AND agent_id = $2 
                    LIMIT 1
                """, params=(business_id, agent_id), fetch=True)
                if rows:
                    agent_name = rows[0].get("agent_name") or ""
            except Exception:
                logging.exception("Failed to load agent_name for %s/%s", business_id, agent_id)

        return templates.TemplateResponse("agent/agent-knowledge.html", {
            "request": request, 
            "agent_id": agent_id or "",
            "agent_name": agent_name or ""
        })
    

    @agent_router.post("/business/agent/{agent_id}/knowledge/add-bulk", response_class=JSONResponse)
    async def knowledge_add_bulk(
        request: Request,
        agent_id: UUID,
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        agent_id = str(agent_id)
        business_id = str(current_user.get("business_id"))
        if not await _agent_belongs_to_business(business_id, agent_id):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"ok": False, "error": "invalid_body"}, status_code=400)

        source_ids = body.get("source_ids") if isinstance(body, dict) else None
        if not source_ids or not isinstance(source_ids, list):
            return JSONResponse({"ok": False, "error": "missing_source_ids"}, status_code=400)

        # sanitize and uniq
        source_ids = list(dict.fromkeys([str(x) for x in source_ids if x]))

        # fetch origin records from mxr.knowledge to copy metadata/uri/title/type
        try:
            rows = await db_conn.execute_query("""
                SELECT source_id, type, uri, title, metadata, updated_at
                FROM mxr.knowledge
                WHERE owner_id = $1 AND source_id = ANY($2::text[])
            """, params=(business_id, source_ids), fetch=True)
        except Exception:
            logging.exception("Failed to select origin sources for bulk add")
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        found_origin_ids = { r.get("source_id") for r in (rows or []) }
        not_found = [sid for sid in source_ids if sid not in found_origin_ids]
        if not rows:
            return JSONResponse({"ok": False, "error": "no_sources_found", "not_found": not_found}, status_code=404)

        now = datetime.datetime.now(datetime.timezone.utc)
        inserted = []
        try:
            for origin in rows:
                origin_meta = origin.get("metadata") or {}
                if isinstance(origin_meta, str):
                    try:
                        origin_meta = json.loads(origin_meta)
                    except Exception:
                        origin_meta = {"raw": origin_meta}

                src_type = origin.get("type") or "url"
                uri = origin.get("uri")
                title = origin.get("title") or uri or origin.get("source_id")
                origin_id = origin.get("source_id")
                origin_meta['origin_source_id'] = origin_id

                # create new unique id for agent knowledge
                new_source_id = str(uuid.uuid4())
                await db_conn.execute_query("""
                    INSERT INTO bots.agent_knowledge (
                        business_id, agent_id, source_id, type, uri, title, status, progress, metadata, created_at, updated_at
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                """, params=(business_id, agent_id, new_source_id, src_type, uri, title, 'pending', 0, json.dumps(origin_meta), now, now), fetch=False)
                inserted.append({"origin_source_id": origin_id, "new_source_id": new_source_id})
        except Exception:
            logging.exception("Failed inserting agent knowledge in bulk")
            return JSONResponse({"ok": False, "error": "insert_failed"}, status_code=500)

        return JSONResponse({"ok": True, "inserted": inserted, "not_found": not_found})


    @agent_router.get("/business/agent/{agent_id}/knowledge/list", response_class=JSONResponse)
    async def knowledge_list(
        request: Request, 
        agent_id: str | UUID, 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        agent_id = str(agent_id)
        if not await _agent_belongs_to_business(business_id, agent_id):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            rows = await db_conn.execute_query("""
                SELECT source_id, type, uri, title, status, progress,
                    to_char(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') AS last_updated,
                    metadata, created_at
                FROM bots.agent_knowledge
                WHERE business_id = $1 AND agent_id = $2
                ORDER BY 
                    created_at DESC
            """, params=(business_id, agent_id), fetch=True)
            serialized = [serialize_record(r) for r in (rows or [])]
        except Exception as e:
            logging.exception("Failed to load knowledge list for %s/%s", business_id, agent_id)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "sources": serialized})
