import re
import os
import docx
import json
import uuid
import httpx
import socket
import shutil
import logging
import asyncio
import datetime
import ipaddress
import urllib.parse
from uuid import UUID
from PyPDF2 import PdfReader
from urllib.parse import quote
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, FileResponse
from fastapi import APIRouter, Depends, Form, Path, HTTPException, Request, UploadFile, File, BackgroundTasks, Query

from src.database.db_connection import db_conn
from src.modules.bots.utils.parse_file import parse_document
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

ROLE_LABELS = {
    "main": "Главный AI-агент",
    "consultant": "AI-консультант",
    "salesperson": "AI-продавец",
    "recruiter": "AI-рекрутер",
}

MAX_PREVIEW_CHARS = 200_000

async def extract_text_from_pdf(path):
    try:
        reader = PdfReader(path)
        pages = []
        for p in reader.pages:
            try:
                pages.append(p.extract_text() or '')
            except Exception:
                pages.append('')
        text = "\n".join(pages)
        return text[:MAX_PREVIEW_CHARS]
    except Exception:
        return None

def extract_text_from_docx(path):
    try:
        doc = docx.Document(path)
        parts = [p.text for p in doc.paragraphs if p.text]
        return "\n".join(parts)[:MAX_PREVIEW_CHARS]
    except Exception:
        return None

async def process_and_update_metadata(business_id, agent_id, source_id, saved_path, title):
    try:
        loop = asyncio.get_running_loop()
        try:
            text = await loop.run_in_executor(None, parse_document, saved_path)
        except Exception as exc:
            logging.exception("parse_document failed for %s: %s", saved_path, exc)
            text = None

        meta = {"saved_path": saved_path}
        if text:
            meta["extracted_text"] = text[:MAX_PREVIEW_CHARS]
            status = 'ready'
            progress = 100
        else:
            meta["tried_parse"] = True
            status = 'pending'
            progress = 0

        await db_conn.execute_query("""
            UPDATE bots.agent_knowledge
                SET metadata = jsonb_strip_nulls(coalesce(metadata::jsonb, '{}'::jsonb) || $4::jsonb),
                    status = $5, 
                    progress = $6, 
                    updated_at = $7
            WHERE business_id = $1 AND agent_id = $2 AND source_id = $3
        """, params=(business_id, agent_id, source_id, json.dumps(meta), status, progress, datetime.datetime.now(datetime.timezone.utc)), fetch=False)
    except Exception:
        logging.exception("process_and_update_metadata failed for %s/%s", agent_id, source_id)


def sanitize_html(raw_html: str) -> str:
    no_scripts = re.sub(r'<script.*?>.*?</script>', '', raw_html, flags=re.IGNORECASE | re.DOTALL)
    no_events = re.sub(r'\s(on\w+)=(".*?"|\'.*?\'|[^\s>]+)', '', no_scripts, flags=re.IGNORECASE | re.DOTALL)
    return no_events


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


def agent_knowledge(agent_router: APIRouter, templates: Jinja2Templates):
    @agent_router.get("/business/agent/knowledge", response_class=HTMLResponse)
    async def get_agent_knowledge(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента - отдаём шаблон + agent_id для JS"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        agent_id = str(current_user.get("agent_id"))
        
        return templates.TemplateResponse("agent/agent-knowledge.html", {"request": request, "agent_id": agent_id})


    @agent_router.api_route("/business/agent/{agent_id}/knowledge/file/{source_id}", methods=["GET", "HEAD"])
    async def knowledge_file(
        request: Request, 
        agent_id: UUID, 
        source_id: str, 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))

        agent_id = str(agent_id)
        if agent_id != str(current_user.get("agent_id")):
            raise HTTPException(status_code=403)

        try:
            rows = await db_conn.execute_query("""
                SELECT source_id, type, uri, title, metadata
                FROM bots.agent_knowledge
                WHERE business_id = $1 AND agent_id = $2 AND source_id = $3
                LIMIT 1
            """, params=(business_id, agent_id, source_id), fetch=True)
        except Exception:
            logging.exception("Failed to load knowledge source for file %s/%s/%s", business_id, agent_id, source_id)
            raise HTTPException(status_code=500)
        if not rows:
            raise HTTPException(status_code=404)

        rec = dict(rows[0])
        meta = rec.get("metadata") or {}
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except Exception:
                meta = {"raw": meta}

        saved_path = meta.get("saved_path") or rec.get("uri")
        logging.info("knowledge_file request: agent=%s source=%s saved_path=%s uri=%s", agent_id, source_id, saved_path, rec.get("uri"))
        if not saved_path:
            logging.warning("knowledge_file: no saved_path for %s/%s", agent_id, source_id)
            raise HTTPException(status_code=404)
        if not os.path.exists(saved_path):
            logging.warning("knowledge_file: file not found on disk: %s (agent=%s source=%s)", saved_path, agent_id, source_id)
            raise HTTPException(status_code=404)

        # return FileResponse(saved_path, filename=rec.get("title") or os.path.basename(saved_path))

        def _content_disposition_inline(fname: str) -> str:
            # если filename ascii - простая форма, иначе RFC5987
            try:
                fname.encode('ascii')
                return f'inline; filename="{fname}"'
            except UnicodeEncodeError:
                return "inline; filename*=UTF-8''{}".format(quote(fname))

        # определяем media type по расширению
        ext = os.path.splitext(saved_path)[1].lower()
        media_type = None
        if ext == '.pdf':
            media_type = 'application/pdf'
        elif ext in ('.html', '.htm'):
            media_type = 'text/html'
        elif ext in ('.txt', '.md'):
            media_type = 'text/plain'
        # иначе оставить media_type = None чтобы Starlette догадался

        # корректный заголовок для inline просмотра
        filename = rec.get('title') or os.path.basename(saved_path)
        headers = {
            'Content-Disposition': _content_disposition_inline(filename)
        }

        # возвращаем FileResponse с явно заданным media_type и заголовком
        return FileResponse(saved_path, media_type=media_type, filename=filename, headers=headers)
