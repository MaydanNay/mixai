import re
import os
import json
import uuid
import httpx
import socket
import shutil
import logging
import asyncio
import datetime
import ipaddress
import unicodedata
import urllib.parse
from uuid import UUID
from urllib.parse import quote
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, BackgroundTasks, Query
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, FileResponse

from src.database.db_connection import db_conn
from src.modules.bots.utils.parse_file import parse_document
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient
from qdrant_client import models as q_models

MAX_PREVIEW_CHARS = 200_000

async def delete_qdrant_points_for_source(agent_id: str, source_id: str, qdrant_client: AsyncQdrantClient, collection: str):
    """Удаляет из Qdrant все точки для заданного agent_id и source_id."""
    if not source_id:
        logging.debug("delete_qdrant_points_for_source called with empty source_id; skip")
        return
    try:
        f = q_models.Filter(must=[
            q_models.FieldCondition(key="agent_id", match=q_models.MatchValue(value=str(agent_id))),
            q_models.FieldCondition(key="source_id", match=q_models.MatchValue(value=str(source_id))),
        ])
        await qdrant_client.delete(collection_name=collection, filter=f)
        logging.info("Deleted qdrant points for agent=%s source=%s", agent_id, source_id)
    except Exception:
        logging.exception("Failed to delete existing qdrant points for %s/%s", agent_id, source_id)


async def delete_qdrant_points_for_agent(agent_id: str, qdrant_client: AsyncQdrantClient, collection: str):
    """Удаляет из Qdrant все точки для заданного agent_id (всё агента)"""
    try:
        f = q_models.Filter(must=[
            q_models.FieldCondition(key="agent_id", match=q_models.MatchValue(value=str(agent_id)))
        ])
        await qdrant_client.delete(collection_name=collection, filter=f)
        logging.info("Deleted all qdrant points for agent=%s", agent_id)
    except Exception:
        logging.exception("Failed to delete existing qdrant points for agent %s", agent_id)


async def index_chunks_to_qdrant(
    qdrant_client: AsyncQdrantClient, collection: str,
    agent_id: str, source_id: str, title: str, text: str,
    openai_client: AsyncOpenAI, chunk_size_chars: int = 3000,
    overlap_chars: int = 300, emb_batch: int = 16, upsert_batch: int = 128
):
    """Разбивает текст на чанки, получает эмбеддинги 
    и кладёт в Qdrant (батчами)."""
    if not text:
        logging.debug("index_chunks_to_qdrant: empty text, skip")
        return

    # chunking
    chunks = []
    i = 0
    L = len(text)
    while i < L:
        end = min(L, i + chunk_size_chars)
        chunk = text[i:end]
        chunks.append((i, chunk))
        if end >= L:
            break
        i = max(0, end - overlap_chars)

    if not chunks:
        logging.debug("index_chunks_to_qdrant: no chunks generated, skip")
        return

    logging.info("[index_chunks_to_qdrant] %d chunks generated for source=%s", len(chunks), source_id)

    # batch embeddings
    embeddings = []
    for start in range(0, len(chunks), emb_batch):
        batch_texts = [c[1] for c in chunks[start:start + emb_batch]]
        try:
            resp = await openai_client.embeddings.create(model="text-embedding-3-small", input=batch_texts)
            embeddings.extend([d.embedding for d in resp.data])
        except Exception:
            logging.exception("[index_chunks_to_qdrant] embeddings.create failed for batch start=%d", start)
            for _ in batch_texts:
                embeddings.append([])

    if len(embeddings) != len(chunks):
        logging.warning("[index_chunks_to_qdrant] embeddings count (%d) != chunks count (%d)", len(embeddings), len(chunks))

    # Формируем точки и upsert в Qdrant
    points = []
    for idx, ((offset, chunk_text), emb) in enumerate(zip(chunks, embeddings)):
        if not emb:
            logging.debug("Skipping chunk idx %d due to empty embedding", idx)
            continue
        payload = {
            "text": chunk_text,
            "source_id": str(source_id),
            "title": title,
            "agent_id": str(agent_id),
            "offset": offset
        }
        point_id = f"{agent_id}___{source_id}___{idx}"
        points.append(q_models.PointStruct(id=point_id, vector=emb, payload=payload))

        if len(points) >= upsert_batch:
            try:
                await qdrant_client.upsert(collection_name=collection, points=points)
                logging.debug("[index_chunks_to_qdrant] upserted %d points", len(points))
            except Exception:
                logging.exception("[index_chunks_to_qdrant] upsert failed for batch")
            points = []
    if points:
        try:
            await qdrant_client.upsert(collection_name=collection, points=points)
            logging.debug("[index_chunks_to_qdrant] upserted final %d points", len(points))
        except Exception:
            logging.exception("[index_chunks_to_qdrant] final upsert failed")


async def process_and_update_metadata(business_id, agent_id, source_id, saved_path, title):
    try:
        loop = asyncio.get_running_loop()
        text = None
        try:
            text = await loop.run_in_executor(None, parse_document, saved_path)
        except Exception as exc:
            logging.exception("parse_document failed for %s: %s", saved_path, exc)
            text = None

        meta = {"saved_path": saved_path}
        status = 'pending'
        progress = 0

        if text:
            meta["extracted_text"] = text[:MAX_PREVIEW_CHARS]
            status = 'ready'
            progress = 100

            try:
                # Индексируем в Qdrant
                qdrant_client = AsyncQdrantClient(
                    url=os.getenv("QDRANT_URL"), 
                    api_key=os.getenv("QDRANT_API_KEY", None)
                )
                openai_key = os.getenv("OPENAI_KEY")
                if not openai_key:
                    logging.warning("OPENAI_KEY not set - skipping qdrant indexing")
                else:
                    openai_client = AsyncOpenAI(api_key=openai_key)
                    collection = "agent_knowledge"

                # Удалить старые точки для source_id
                await delete_qdrant_points_for_source(agent_id, source_id, qdrant_client, collection)

                # Индексируем батчами
                await index_chunks_to_qdrant(qdrant_client, collection, agent_id, source_id, title, text, openai_client)
            except Exception:
                logging.exception("[process_and_update_metadata] indexing to qdrant failed")
        else:
            meta["tried_parse"] = True

        await db_conn.execute_query("""
            UPDATE bots.agent_knowledge
                SET metadata = jsonb_strip_nulls(coalesce(metadata::jsonb, '{}'::jsonb) || $4::jsonb),
                    status = $5, 
                    progress = $6, 
                    updated_at = $7
            WHERE business_id = $1 AND agent_id = $2 AND source_id = $3
        """, params=(business_id, agent_id, source_id, json.dumps(meta), 
            status, progress, datetime.datetime.now(datetime.timezone.utc)), fetch=False)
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


def safe_filename(orig_name, maxlen=200):
    name = os.path.basename(orig_name or "uploaded")
    name = unicodedata.normalize('NFKC', name)
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if len(name) > maxlen:
        name = name[:maxlen]
    return name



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
        agent_id = request.session.get('selected_agent_id')
        if agent_id:
            ok = await _agent_belongs_to_business(str(current_user.get("business_id")), agent_id)
            if not ok:
                request.session.pop('selected_agent_id', None)
                agent_id = ""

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


    @agent_router.post("/business/agent/{agent_id}/knowledge/add", response_class=JSONResponse)
    async def knowledge_add(
        request: Request, 
        agent_id: UUID, 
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
            metadata["text"] = content
            uri = None

        # site is treated as special url that worker will crawl deeply
        if src_type == "site":
            if not uri:
                return JSONResponse({"ok": False, "error": "missing_uri"}, status_code=400)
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
            """, params=(business_id, agent_id, source_id, src_type, uri, title, 
                'pending', 0, json.dumps(metadata), now, now), fetch=False)
        except Exception:
            logging.exception("Failed to insert knowledge source for %s/%s", business_id, agent_id)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "source_id": source_id})


    @agent_router.post("/business/agent/{agent_id}/knowledge/upload", response_class=JSONResponse)
    async def knowledge_upload(
        request: Request,
        agent_id: UUID, 
        file: UploadFile = File(...), 
        background_tasks: BackgroundTasks = None, 
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))

        # Проверяем AI-агента
        agent_id = str(agent_id)
        if not await _agent_belongs_to_business(business_id, agent_id):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        tmpdir = "/tmp/agent_knowledge_uploads"
        os.makedirs(tmpdir, exist_ok=True)
        try:
            os.chmod(tmpdir, 0o700)
        except Exception:
            pass

        # безопасная генерация имени файла
        orig_name = os.path.basename(file.filename or "uploaded")
        safe_orig = safe_filename(orig_name)
        filename = f"{uuid.uuid4().hex}_{safe_orig}"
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

        # Проверка размера:
        MAX_UPLOAD_BYTES = 50 * 1024 * 1024
        try:
            size = os.path.getsize(dest)
            if size > MAX_UPLOAD_BYTES:
                try: os.remove(dest)
                except: pass
                return JSONResponse({"ok": False, "error": "file_too_large"}, status_code=413)
        except Exception:
            pass

        source_id = str(uuid.uuid4())
        now = datetime.datetime.now(datetime.timezone.utc)

        extracted = None
        loop = asyncio.get_running_loop()
        try:
            extracted = await loop.run_in_executor(None, parse_document, dest)
            if extracted:
                extracted = extracted[:MAX_PREVIEW_CHARS]
        except FileNotFoundError:
            extracted = None
        except Exception:
            logging.exception("parse_document failed for %s", dest)
            extracted = None

        metadata = {
            "saved_path": dest, 
            "orig_filename": orig_name, 
            "safe_filename": safe_orig
        }
        status = 'pending'
        progress = 0
        if extracted:
            metadata["extracted_text"] = extracted
            status = 'ready'
            progress = 100
        else:
            if background_tasks is not None:
                background_tasks.add_task(process_and_update_metadata, business_id, agent_id, source_id, dest, safe_orig)

        try:
            await db_conn.execute_query("""
                INSERT INTO bots.agent_knowledge (
                    business_id, agent_id, source_id, type, uri, 
                    title, status, progress, metadata, created_at, updated_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """, params=(business_id, agent_id, source_id, 'file', None, safe_orig, 
                status, progress, json.dumps(metadata), now, now), fetch=False)
        except Exception:
            logging.exception("Failed to insert uploaded knowledge source")
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True, "source_id": source_id})



    @agent_router.post("/business/agent/{agent_id}/knowledge/reindex", response_class=JSONResponse)
    async def knowledge_reindex(
        request: Request, 
        agent_id: UUID, 
        current_user: dict = Depends(get_current_entity)
    ):
        """Запуск переиндексации: body { source_id: <id> } или { all: true }.
        В этой реализации мы просто ставим status='pending', progress=0 - worker должен подобрать задания.
        """
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
        
        agent_id = str(agent_id)
        if not await _agent_belongs_to_business(business_id, agent_id):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            body = await request.json()
        except Exception:
            body = {}

        source_id = body.get("source_id")
        all_flag = bool(body.get("all"))
        now = datetime.datetime.now(datetime.timezone.utc)

        try:
            # удаление точек Qdrant: только в зависимости от параметров
            qdrant_client = AsyncQdrantClient(
                url=os.getenv("QDRANT_URL"), 
                api_key=os.getenv("QDRANT_API_KEY", None)
            )
            collection = "agent_knowledge"
            if all_flag:
                await delete_qdrant_points_for_agent(agent_id, qdrant_client, collection)
            elif source_id:
                await delete_qdrant_points_for_source(agent_id, source_id, qdrant_client, collection)
        except Exception:
            logging.exception("Failed to delete qdrant points for reindex %s/%s", agent_id, source_id)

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


    @agent_router.post("/business/agent/{agent_id}/knowledge/remove", response_class=JSONResponse)
    async def knowledge_remove(
        request: Request, 
        agent_id: UUID, 
        current_user: dict = Depends(get_current_entity)
    ):
        """Удаляет источник по source_id из body"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))

        # Проверяем AI-агента
        agent_id = str(agent_id)
        if not await _agent_belongs_to_business(business_id, agent_id):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"ok": False, "error": "invalid_body"}, status_code=400)
        source_id = body.get("source_id")
        if not source_id:
            return JSONResponse({"ok": False, "error": "missing_source_id"}, status_code=400)

        try:
            qdrant_client = AsyncQdrantClient(
                url=os.getenv("QDRANT_URL"), 
                api_key=os.getenv("QDRANT_API_KEY", None)
            )
            collection = "agent_knowledge"
            await delete_qdrant_points_for_source(agent_id, source_id, qdrant_client, collection)
        except Exception:
            logging.exception("Failed to delete qdrant points for %s/%s", agent_id, source_id)

        try:
            await db_conn.execute_query("""
                DELETE FROM bots.agent_knowledge
                WHERE business_id = $1 AND agent_id = $2 AND source_id = $3
            """, params=(business_id, agent_id, source_id), fetch=False)
        except Exception:
            logging.exception("Failed to remove knowledge source")
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)

        return JSONResponse({"ok": True})


    @agent_router.get("/business/agent/{agent_id}/knowledge/export", response_class=JSONResponse)
    async def knowledge_export(
        request: Request, 
        agent_id: UUID, 
        current_user: dict = Depends(get_current_entity)
    ):
        """Экспорт всех источников в JSON"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
        
        agent_id = str(agent_id)
        if not await _agent_belongs_to_business(business_id, agent_id):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            rows = await db_conn.execute_query("""
                SELECT source_id, type, uri, title, status, 
                    progress, metadata, created_at, updated_at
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



    @agent_router.get("/business/agent/{agent_id}/knowledge/view", response_class=JSONResponse)
    async def knowledge_view(
        request: Request,
        agent_id: UUID,
        source_id: str = None,
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        if not source_id:
            return JSONResponse({"ok": False, "error": "missing_source_id"}, status_code=400)
        business_id = str(current_user.get("business_id"))

        # Проверяем AI-агента
        agent_id = str(agent_id)
        if not await _agent_belongs_to_business(business_id, agent_id):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)

        try:
            rows = await db_conn.execute_query("""
                SELECT source_id, type, uri, title, 
                    status, progress, metadata, created_at, updated_at
                FROM bots.agent_knowledge
                WHERE business_id = $1 AND agent_id = $2 AND source_id = $3
                LIMIT 1
            """, params=(business_id, agent_id, source_id), fetch=True)
        except Exception:
            logging.exception("Failed to load knowledge source for view %s/%s/%s", business_id, agent_id, source_id)
            return JSONResponse({"ok": False, "error": "db_error"}, status_code=500)
        if not rows:
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)

        rec = dict(rows[0])
        meta = rec.get("metadata") or {}
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except Exception:
                meta = {"raw": meta}

        src_type = rec.get("type")
        title = rec.get("title") or rec.get("uri") or rec.get("source_id")

        # text stored directly in metadata
        if src_type == "text":
            content = meta.get("text", "")
            return JSONResponse({"ok": True, "type": "text", "content": content, "title": title, "source_id": rec.get("source_id")})

        # url/site
        if src_type in ("url", "site"):
            uri = rec.get("uri")
            return JSONResponse({"ok": True, "type": "url", "uri": uri, "title": title, "source_id": rec.get("source_id")})

        # file: preview text-like files, otherwise give file_url for download/iframe
        if src_type == "file":
            saved_path = meta.get("saved_path")
            if not saved_path:
                return JSONResponse({"ok": False, "error": "no_file"}, status_code=404)
            
            # если worker заранее положил извлечённый текст в metadata, вернуть его как preview
            for key in ("text", "extracted_text", "preview_text", "ocr_text"):
                if isinstance(meta, dict) and meta.get(key):
                    content = meta.get(key) or ""
                    truncated = False
                    if isinstance(content, (bytes, bytearray)):
                        try:
                            content = content.decode("utf-8", errors="replace")
                        except:
                            content = str(content)
                    file_url = f"/business/agent/{agent_id}/knowledge/file/{rec.get('source_id')}"
                    return JSONResponse({
                        "ok": True,
                        "type": "text",
                        "content": content,
                        "title": title,
                        "truncated": truncated,
                        "source_id": rec.get("source_id"),
                        "file_url": file_url,
                        "filename": rec.get("title")
                    })

            # если metadata содержит публичную ссылку на файл, вернуть её
            if isinstance(meta, dict) and meta.get("file_url"):
                return JSONResponse({"ok": True, "type": "file", "file_url": meta.get("file_url"), "filename": rec.get("title"), "title": title, "source_id": rec.get("source_id")})

            ext = os.path.splitext(saved_path)[1].lower()
            if ext in (".txt", ".md", ".html"):
                MAX_PREVIEW_CHARS = 200_000
                truncated = False
                try:
                    with open(saved_path, "r", encoding="utf-8", errors="replace") as fh:
                        content = fh.read(MAX_PREVIEW_CHARS + 1)
                        if len(content) > MAX_PREVIEW_CHARS:
                            truncated = True
                            content = content[:MAX_PREVIEW_CHARS]
                except Exception:
                    logging.exception("Failed to read file for preview %s", saved_path)
                    content = ""
                return JSONResponse({"ok": True, "type": "text", "content": content, "title": title, "truncated": truncated, "source_id": rec.get("source_id")})
            
            file_url = f"/business/agent/{agent_id}/knowledge/file/{rec.get('source_id')}"
            return JSONResponse({
                "ok": True, 
                "type": "file", 
                "file_url": file_url, 
                "filename": rec.get("title"), 
                "title": title, 
                "source_id": rec.get("source_id")
            })

        return JSONResponse({"ok": False, "error": "unsupported_type"}, status_code=400)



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

        # Проверяем AI-агента
        agent_id = str(agent_id)
        if not await _agent_belongs_to_business(business_id, agent_id):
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

        saved_path = meta.get("saved_path")
        if not saved_path:
            logging.warning("knowledge_file: no saved_path for %s/%s", agent_id, source_id)
            raise HTTPException(status_code=404)
        if not os.path.exists(saved_path):
            logging.warning("knowledge_file: file not found on disk: %s (agent=%s source=%s)", saved_path, agent_id, source_id)
            raise HTTPException(status_code=404)

        def _content_disposition_inline(fname: str) -> str:
            try:
                fname.encode('ascii')
                return f'inline; filename="{fname}"'
            except UnicodeEncodeError:
                return "inline; filename*=UTF-8''{}".format(quote(fname))

        # Определяем media type по расширению
        ext = os.path.splitext(saved_path)[1].lower()
        media_type = None
        if ext == '.pdf':
            media_type = 'application/pdf'
        elif ext in ('.html', '.htm'):
            media_type = 'text/html'
        elif ext in ('.txt', '.md'):
            media_type = 'text/plain'
        if media_type is None:
            media_type = 'application/octet-stream'

        # корректный заголовок для inline просмотра
        filename = meta.get('orig_filename') or os.path.basename(saved_path)
        headers = {'Content-Disposition': _content_disposition_inline(filename)}
        return FileResponse(
            saved_path, 
            media_type=media_type, 
            filename=filename, 
            headers=headers
        )



    @agent_router.get("/business/agent/{agent_id}/knowledge/preview")
    async def preview_url(
        request: Request,
        agent_id: UUID,
        url: str = Query(...),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        if not await _agent_belongs_to_business(business_id, agent_id):
            return PlainTextResponse("forbidden", status_code=403)

        # Парсим URL и валидируем хост
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname
        if not host:
            return PlainTextResponse("Invalid URL", status_code=400)

        # resolve host in executor (чтобы не блокировать loop) и проверить IP на приватность
        loop = asyncio.get_running_loop()
        try:
            infos = await loop.run_in_executor(None, socket.getaddrinfo, host, None)
        except Exception:
            return PlainTextResponse("Preview not available", status_code=400)

        for info in infos:
            sockaddr = info[4]
            ip = sockaddr[0]
            try:
                ip_obj = ipaddress.ip_address(ip)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                    return PlainTextResponse("Preview not available", status_code=400)
            except Exception:
                return PlainTextResponse("Preview not available", status_code=400)

        # безопасный запрос с таймаутом и лимитом
        MAX_BYTES = 300_000  # максимум, который допустим для предпросмотра
        timeout = httpx.Timeout(6.0, read=6.0)
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                r = await client.get(url)
                if r.status_code != 200:
                    return PlainTextResponse("Preview not available", status_code=400)
                ctype = r.headers.get("content-type", "")
                if "text/html" not in ctype.lower():
                    return PlainTextResponse("Preview not available", status_code=400)
                content_bytes = r.content
                if len(content_bytes) > MAX_BYTES:
                    return PlainTextResponse("Preview not available", status_code=400)
                html = content_bytes.decode('utf-8', errors='replace')
        except Exception:
            logging.exception("Preview request failed for url %s", url)
            return PlainTextResponse("Preview not available", status_code=400)

        sanitized = sanitize_html(html)
        return HTMLResponse(sanitized)


    @agent_router.get("/business/agent/{agent_id}/knowledge/file_preview")
    async def knowledge_file_preview(
        request: Request,
        agent_id: UUID,
        source_id: str = Query(...),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        if not await _agent_belongs_to_business(business_id, agent_id):
            return PlainTextResponse("forbidden", status_code=403)

        # получаем запись, как в knowledge_file
        try:
            rows = await db_conn.execute_query("""
                SELECT source_id, type, uri, title, metadata
                FROM bots.agent_knowledge
                WHERE business_id = $1 AND agent_id = $2 AND source_id = $3
                LIMIT 1
            """, params=(str(current_user.get("business_id")), str(agent_id), source_id), fetch=True
            )
        except Exception:
            logging.exception("Failed to load knowledge source for file_preview %s", source_id)
            return PlainTextResponse("error", status_code=500)

        if not rows:
            return PlainTextResponse("not found", status_code=404)

        rec = dict(rows[0])
        meta = rec.get("metadata") or {}
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except Exception:
                meta = {"raw": meta}

        saved_path = meta.get("saved_path")
        if not saved_path or not os.path.exists(saved_path):
            return PlainTextResponse("not found", status_code=404)

        file_endpoint = f"/business/agent/{agent_id}/knowledge/file/{source_id}"
        html = f"""
            <!doctype html>
            <html>
                <head>
                    <meta charset="utf-8">
                    <title>
                        {sanitize_html(rec.get('title') or '')}
                    </title>
                </head>
                <body style="margin: 0; background: #000; color: #fff">
                    <iframe src="{file_endpoint}" style="width: 100%; height:100vh; border: 0;"></iframe>
                </body>
            </html>
        """
        return HTMLResponse(html)
