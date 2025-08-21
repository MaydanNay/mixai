import re
import json
import uuid
import logging
import datetime
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Form, Path, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi import UploadFile, File, BackgroundTasks
import os
import shutil
from uuid import UUID

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

ROLE_LABELS = {
    "main": "Главный AI-агент",
    "consultant": "AI-консультант",
    "salesperson": "AI-продавец",
    "marketer": "AI-маркетолог",
    "recruiter": "AI-рекрутер",
}


def serialize_record(rec):
    d = dict(rec)  # asyncpg.Record -> dict
    # parse metadata if stored as JSON-string
    meta = d.get("metadata")
    if isinstance(meta, str):
        try:
            d["metadata"] = json.loads(meta)
        except Exception:
            d["metadata"] = meta
    # normalize common non-serializable types
    for k, v in list(d.items()):
        if isinstance(v, datetime.datetime):
            # форматируем в UTC строкой
            try:
                d[k] = v.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                d[k] = str(v)
        elif isinstance(v, UUID):
            d[k] = str(v)
        # если вдруг bytes
        elif isinstance(v, (bytes, bytearray)):
            try:
                d[k] = v.decode()
            except Exception:
                d[k] = str(v)
    return d


def agent_knowledge(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/agent/knowledge", response_class=HTMLResponse)
    async def get_agent_knowledge(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента — отдаём шаблон + agent_id для JS"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        agent_id = str(current_user.get("agent_id"))
        
        return templates.TemplateResponse("agent/agent-knowledge.html", {"request": request, "agent_id": agent_id})


    @business_router.get("/business/agent/{agent_id}/knowledge/list", response_class=JSONResponse)
    async def knowledge_list(agent_id: str | UUID, request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("business_id"):
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)
        business_id = str(current_user.get("business_id"))

        agent_id = str(agent_id)
        if agent_id != str(current_user.get("agent_id")):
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
            """, params=((business_id), agent_id), fetch=True)
            serialized = [serialize_record(r) for r in (rows or [])]
        except Exception as e:
            logging.exception("Failed to load knowledge list for %s/%s", business_id, agent_id)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "sources": serialized})


    @business_router.post("/business/agent/{agent_id}/knowledge/add", response_class=JSONResponse)
    async def knowledge_add(
        agent_id: UUID, 
        request: Request, 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)

        agent_id = str(agent_id)
        business_id = str(current_user.get("business_id"))
        if agent_id != str(current_user.get("agent_id")):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"ok": False, "error": "invalid_body"}, status_code=400)

        src_type = body.get("type", "url")
        uri = body.get("uri")
        title = body.get("title") or uri or 'source'
        metadata = {}

        # handle text source
        if src_type == "text":
            content = body.get("content", "")
            if not content:
                return JSONResponse({"ok": False, "error": "missing_content"}, status_code=400)
            # можно сохранить текст прямо в metadata (или сохранить файл и положить путь)
            metadata["text"] = content
            # uri can be null for text
            uri = None

        # site is treated as special url that worker will crawl deeply
        if src_type == "site":
            if not uri:
                return JSONResponse({"ok": False, "error": "missing_uri"}, status_code=400)
            # mark intent to crawl site
            metadata["crawl_type"] = "site"

        # basic validation for url-type when required
        if src_type in ("url", "site") and not uri:
            return JSONResponse({"ok": False, "error": "missing_uri"}, status_code=400)

        source_id = str(uuid.uuid4())
        now = datetime.datetime.now(datetime.timezone.utc)
        try:
            await db_conn.execute_query("""
                INSERT INTO bots.agent_knowledge (
                    business_id, agent_id, source_id, type, uri, title, 
                    status, progress, metadata, created_at, updated_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """, params=(business_id, agent_id, source_id, src_type, uri, title, 'pending', 0, json.dumps(metadata), now, now), fetch=False)
        except Exception:
            logging.exception("Failed to insert knowledge source for %s/%s", business_id, agent_id)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "source_id": source_id})



    @business_router.post("/business/agent/{agent_id}/knowledge/upload", response_class=JSONResponse)
    async def knowledge_upload(agent_id: UUID, file: UploadFile = File(...), current_user: dict = Depends(get_current_entity)):
        """Загружает файл и создаёт запись источника.
        Файл сохраняется во временную директорию (пример).
        """
        if not current_user or not current_user.get("business_id"):
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)
        business_id = str(current_user.get("business_id"))
        
        agent_id = str(agent_id)
        if agent_id != str(current_user.get("agent_id")):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        # save file to /tmp (или другой storage)
        tmpdir = "/tmp/agent_knowledge_uploads"
        os.makedirs(tmpdir, exist_ok=True)
        filename = f"{uuid.uuid4().hex}_{file.filename}"
        dest = os.path.join(tmpdir, filename)
        try:
            with open(dest, "wb") as fh:
                shutil.copyfileobj(file.file, fh)
        except Exception:
            logging.exception("Failed to save uploaded file")
            return JSONResponse({"ok": False, "error": "save_failed"}, status_code=500)
        finally:
            try: file.file.close()
            except: pass

        source_id = str(uuid.uuid4())
        now = datetime.datetime.now(datetime.timezone.utc)
        try:
            await db_conn.execute_query("""
                INSERT INTO bots.agent_knowledge (
                    business_id, agent_id, source_id, type, uri, title, status, progress, metadata, created_at, updated_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """, params=(business_id, agent_id, source_id, 'file', dest, file.filename, 'pending', 0, json.dumps({"saved_path": dest}), now, now), fetch=False)
        except Exception:
            logging.exception("Failed to insert uploaded knowledge source")
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "source_id": source_id})


    @business_router.post("/business/agent/{agent_id}/knowledge/reindex", response_class=JSONResponse)
    async def knowledge_reindex(agent_id: UUID, request: Request, current_user: dict = Depends(get_current_entity)):
        """Запуск переиндексации: body { source_id: <id> } или { all: true }.
        В этой реализации мы просто ставим status='pending', progress=0 — worker должен подобрать задания.
        """
        if not current_user or not current_user.get("business_id"):
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)
        business_id = str(current_user.get("business_id"))
        
        agent_id = str(agent_id)
        if agent_id != str(current_user.get("agent_id")):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            body = await request.json()
        except Exception:
            body = {}

        source_id = body.get("source_id")
        all_flag = bool(body.get("all"))

        now = datetime.datetime.now(datetime.timezone.utc)
        try:
            if all_flag:
                await db_conn.execute_query("""
                    UPDATE bots.agent_knowledge
                        SET status = 'pending', 
                            progress = 0, 
                            updated_at = $3
                    WHERE business_id = $1 AND agent_id = $2
                """, params=(business_id, agent_id, now), fetch=False)
            elif source_id:
                await db_conn.execute_query("""
                    UPDATE bots.agent_knowledge
                        SET status = 'pending', 
                            progress = 0, 
                            updated_at = $4
                    WHERE business_id = $1 AND agent_id = $2 AND source_id = $3
                """, params=(business_id, agent_id, source_id, now), fetch=False)
            else:
                return JSONResponse({"ok": False, "error": "missing_params"}, status_code=400)
        except Exception:
            logging.exception("Failed to start reindex for %s/%s", business_id, agent_id)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True})


    @business_router.post("/business/agent/{agent_id}/knowledge/remove", response_class=JSONResponse)
    async def knowledge_remove(agent_id: UUID, request: Request, current_user: dict = Depends(get_current_entity)):
        """Удаляет источник: body { source_id: <id> }
        """
        if not current_user or not current_user.get("business_id"):
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)
        business_id = str(current_user.get("business_id"))

        agent_id = str(agent_id)
        if agent_id != str(current_user.get("agent_id")):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"ok": False, "error": "invalid_body"}, status_code=400)
        source_id = body.get("source_id")
        if not source_id:
            return JSONResponse({"ok": False, "error": "missing_source_id"}, status_code=400)

        try:
            await db_conn.execute_query("""
                DELETE FROM bots.agent_knowledge
                WHERE business_id = $1 AND agent_id = $2 AND source_id = $3
            """, params=(business_id, agent_id, source_id), fetch=False)
        except Exception:
            logging.exception("Failed to remove knowledge source")
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True})


    @business_router.get("/business/agent/{agent_id}/knowledge/export", response_class=JSONResponse)
    async def knowledge_export(agent_id: UUID, request: Request, current_user: dict = Depends(get_current_entity)):
        """Экспорт всех источников в JSON (скачивание).
        """
        if not current_user or not current_user.get("business_id"):
            return JSONResponse({"ok": False, "error": "unauthorized"}, status_code=401)
        business_id = str(current_user.get("business_id"))
        
        agent_id = str(agent_id)
        if agent_id != str(current_user.get("agent_id")):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            rows = await db_conn.execute_query("""
                SELECT source_id, type, uri, title, status, progress, metadata, created_at, updated_at
                FROM bots.agent_knowledge
                WHERE business_id = $1 AND agent_id = $2
                ORDER BY 
                    created_at DESC
            """, params=(business_id, agent_id), fetch=True)
            serialized = [serialize_record(r) for r in (rows or [])]
        except Exception:
            logging.exception("Failed to export knowledge")
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "agent_id": agent_id, "sources": serialized})






