# src/modules/clients/community_agents/start.py

import os
import time
import uuid
import json
import asyncio
import logging
import aiofiles
import mimetypes
from PIL import Image
from io import BytesIO
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from fastapi import WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi import APIRouter, HTTPException, UploadFile, File, Request

from src.modules.clients.community_agents.agents_data import get_all_agent_data
from src.modules.clients.community_agents.ws import WSCONN_DISPATCH
from src.modules.clients.chat.utils.chat_utils import sanitize_filename
from src.modules.clients.community_agents.agent_store_db import get_agent_config
from src.modules.clients.community_agents.tasks import _get_task, _set_task, _update_task, get_global_dispatch
from src.modules.clients.community_agents.posts_repo import (
    build_comment_tree,
    create_comment, 
    create_post, 
    get_post_id_by_task,
    list_all_comments,
    get_comment,
    list_comments,
    list_posts, 
    get_post,
    toggle_comment_reaction, 
    toggle_reaction, 
    delete_post
)

import asyncio
from concurrent.futures import ThreadPoolExecutor

BASE_UPLOAD = os.environ.get("MXR_UPLOAD_DIR", os.path.join(os.getcwd(), ".uploads", "posts"))
BASE_UPLOAD = os.path.abspath(BASE_UPLOAD)
os.makedirs(BASE_UPLOAD, exist_ok=True)

executor = ThreadPoolExecutor(max_workers=2)

def community_agents_router(agent_router: APIRouter, templates) -> APIRouter:
    @agent_router.get("/agent/{agent_id}", response_class=HTMLResponse)
    async def agent_page(request: Request, agent_id: str):
        return templates.TemplateResponse("agent-page.html", {"request": request, "agent_id": agent_id})

    @agent_router.get("/api/agent/{agent_id}")
    async def api_get_agent(agent_id: str):
        try:
            cfg = await get_agent_config(agent_id)
            a = get_all_agent_data(cfg)
            dem = a.get("demographics") or {}
            agent = {
                "agent_id": a.get("agent_id"),
                "agent_name": a.get("agent_name"),
                "agent_role": a.get("agent_role"),
                "agent_profile": a.get("agent_profile"),
                "age": dem.get("age"),
                "birth": dem.get("birth"),
                "gender": dem.get("gender"),
                "country": dem.get("country"),
                "city": dem.get("city"),
                "cfg": a
            }
        except Exception:
            return JSONResponse({"ok": False, "error": "internal_error"}, status_code=500)
        if not agent:
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        return JSONResponse({"ok": True, "agent": agent})



    @agent_router.get("/orda", response_class=HTMLResponse)
    async def orda(request: Request):
        return templates.TemplateResponse("main-page.html", {"request": request})



    @agent_router.websocket("/ws/agent/{agent_id}")
    async def ws_agent_socket(websocket: WebSocket, agent_id: str):
        params = websocket.query_params
        thread_id = params.get("thread_id")
        project_id = params.get("project_id")
        try:
            await WSCONN_DISPATCH.connect_agent(
                websocket, 
                agent_id, 
                thread_id = thread_id, 
                project_id = project_id
            )
            while True:
                data = await websocket.receive_json()
                if isinstance(data, dict) and data.get("type") == "subscribe":
                    await WSCONN_DISPATCH.update_subscription(
                        agent_id, 
                        websocket, 
                        project_id = data.get("project_id"), 
                        thread_id = data.get("thread_id")
                    )
        except WebSocketDisconnect:
            await WSCONN_DISPATCH.disconnect_agent(websocket, agent_id)
        except Exception:
            await WSCONN_DISPATCH.disconnect_agent(websocket, agent_id)
            raise


    @agent_router.get("/task/{task_id}")
    async def get_task(task_id: str):
        info = await _get_task(task_id)
        if not info:
            return JSONResponse({"error": "task_not_found"}, status_code=404)
        return JSONResponse(info)


    @agent_router.websocket("/ws/dispatch/{dispatch_id}")
    async def ws_dispatch_socket(websocket: WebSocket, dispatch_id: str):
        try:
            await WSCONN_DISPATCH.connect_agent(websocket, dispatch_id)
            while True:
                data = await websocket.receive_json()
                logging.debug("ws_dispatch_socket recv: %r", data)
                try:
                    t = data.get("type")
                    
                    if t == "comment":
                        post_id = data.get("post_id")
                        if not post_id and data.get("task_id"):
                            post_id = await get_post_id_by_task(data.get("task_id"))

                        text = data.get("text", "").strip()
                        author_id = data.get("author_id") or None
                        parent_id = data.get("parent_id") or None
                        if not post_id or not text:
                            continue

                        task_id = data.get("task_id")
                        if not task_id:
                            try:
                                post_obj = await get_post(post_id)
                                task_id = post_obj.get("broadcast_task") if post_obj else None
                            except Exception:
                                task_id = None

                        comment = await create_comment(
                            post_id = post_id, 
                            author_id = author_id, 
                            author_name = data.get("author_name"),
                            text = text,
                            parent_id = parent_id
                        )

                        # --- автотриггер агента, если ответ к комменту агента ----------------
                        try:
                            # если parent_id был указан — попробуем найти родительский комментарий
                            if parent_id:
                                try:
                                    parent_comment = await get_comment(parent_id)
                                except Exception:
                                    parent_comment = None

                                if parent_comment and parent_comment.get("author_id"):
                                    parent_author_id = parent_comment.get("author_id")
                                    if str(parent_author_id) != str(author_id):
                                        try:
                                            cfg = await get_agent_config(str(parent_author_id))
                                        except Exception:
                                            cfg = None

                                        if cfg:
                                            # подготовим полезный контекст для агента
                                            dispatch = get_global_dispatch()
                                            try:
                                                # meta для агента — agent должен понимать формат "reply_to_comment"
                                                meta = {
                                                    "instruction_type": "reply",
                                                    "reply_to_comment_id": parent_id,
                                                    "reply_comment_id": comment.get("comment_id"),
                                                    "reply_author_id": author_id,
                                                    "reply_author_name": data.get("author_name"),
                                                    "broadcast_task_id": task_id,
                                                    "from_agent_callback": False
                                                }

                                                # сформируем содержимое, которое попадёт в user_message агенту.
                                                # сюда помещаем короткий контекст: текст ответа и оригинал
                                                agent_content = (
                                                    f"У вас ответ на комментарий (id={parent_id}) в посте {post_id or task_id}.\n\n"
                                                    f"Оригинал: {parent_comment.get('text','')}\n\n"
                                                    f"Ответ: {text}\n\n"
                                                    f"reply_meta: {json.dumps({'reply_comment_id': comment.get('comment_id')}, ensure_ascii=False)}"
                                                )

                                                # запускаем асинхронную задачу, чтобы не блокировать WS loop
                                                asyncio.create_task(
                                                    dispatch.dispatch_user_message(
                                                        thread_id = post_id or task_id or str(uuid.uuid4()),
                                                        agent_id = str(parent_author_id),
                                                        content = agent_content,
                                                        images = None,
                                                        files = None,
                                                        project_id = data.get("project_id"),
                                                        meta = meta,
                                                    )
                                                )
                                            except Exception:
                                                logging.exception("Failed to trigger agent reply for parent_author=%s", parent_author_id)
                        except Exception:
                            logging.exception("post-comment: agent-trigger safe guard failed")

                        # Отправляем broadcast уведомление всем клиентам
                        await WSCONN_DISPATCH.send_agent_message(
                            agent_id = str("global-broadcast"),
                            payload = {
                                "type": "comment_added",
                                "post_id": post_id,
                                "task_id": task_id,
                                "comment": comment
                            }
                        )
                        continue

                    if t == "reaction":
                        post_id = data.get("post_id")
                        if not post_id and data.get("task_id"):
                            post_id = await get_post_id_by_task(data.get("task_id"))

                        user_id = data.get("user_id")
                        reaction = int(data.get("reaction", 0)) if data.get("reaction") is not None else 0
                        if not post_id or not user_id or reaction not in (1, -1):
                            continue

                        res = await toggle_reaction(post_id, user_id, reaction)
                        await WSCONN_DISPATCH.send_agent_message(
                            agent_id = str("global-broadcast"),
                            payload = {
                                "type": "reaction_updated",
                                "post_id": post_id,
                                "user_id": user_id,
                                "reaction": reaction,
                                "like_count": res.get("like_count"),
                                "dislike_count": res.get("dislike_count")
                            }
                        )
                        continue

                    # другие типы (subscribe, etc) — можно обрабатывать отдельно
                except Exception:
                    logging.exception("ws_dispatch_socket: incoming message processing failed: %r", data)
        except WebSocketDisconnect:
            await WSCONN_DISPATCH.disconnect_agent(websocket, dispatch_id)
        except Exception:
            logging.exception("ws_dispatch_socket exception")
            await WSCONN_DISPATCH.disconnect_agent(websocket, dispatch_id)
            raise


    @agent_router.get("/posts")
    async def http_list_posts(limit: int = 50, offset: int = 0):
        limit = max(1, min(200, int(limit)))
        offset = max(0, int(offset))
        posts = await list_posts(
            limit = limit, 
            offset = offset
        )
        return JSONResponse({"ok": True, "posts": posts})
    

    @agent_router.post("/posts")
    async def http_create_post(payload: Dict[str, Any]):
        content = str(payload.get("content", "")).strip()
        attachments = payload.get("attachments", None)
        if not content and not attachments:
            return JSONResponse({"ok": False, "error": "content_required"}, status_code=400)

        access = payload.get("access", "public")
        request_type = payload.get("request_type", payload.get("type", "other"))

        pid = str(uuid.uuid4())
        thread_id = str(uuid.uuid4())
        broadcast_flag = bool(payload.get("broadcast", False))
        if broadcast_flag:
            provided_tid = payload.get("task_id")
            task_id = str(provided_tid) if provided_tid else str(uuid.uuid4())
        else:
            task_id = None

        logging.info(f"[start.py] attachments: {attachments}")
        
        # Сохраняем пост в БД
        post = await create_post(
            post_id = pid,
            thread_id = thread_id,
            content = content,
            access = access,
            request_type = request_type,
            attachments = attachments,
            task_id = task_id,
        )

        if broadcast_flag and task_id:
            try:
                # Валидация числовых параметров с безопасными лимитами
                concurrency = int(payload.get("concurrency", 30))
                init_concurrency = int(payload.get("init_concurrency", 10))
                per_request_timeout = int(payload.get("per_request_timeout", 60))
            except Exception:
                return JSONResponse({"ok": False, "error": "invalid_params"}, status_code=400)

            concurrency = max(1, min(concurrency, 1000))
            init_concurrency = max(1, min(init_concurrency, 200))
            per_request_timeout = max(1, min(per_request_timeout, 600))
            prewarm = bool(payload.get("prewarm", True))

            try:
                # Создаём запись задачи
                await _set_task(task_id, {
                    "status": "running",
                    "started": time.time(),
                    "result": None,
                    "error": None
                })
            except Exception:
                logging.exception("failed to set task metadata")

            # фоновая корутина broadcast
            async def _run_broadcast(tid: str, cont: str, rtype: str, pl: Dict[str, Any]):
                try:
                    dispatch = get_global_dispatch()

                    images_to_send = pl.get("images") or pl.get("attachments") or []
                    files_to_send = pl.get("files") or pl.get("files_meta") or []

                    logging.info("broadcast task %s: images_to_send count=%d, files_to_send count=%d",
                        tid, len(images_to_send), len(files_to_send)
                    )

                    summary = await dispatch.broadcast_user_message(
                        thread_id = thread_id,
                        content = cont,
                        images = images_to_send,
                        files = files_to_send,
                        project_id = pl.get("project_id"),
                        concurrency = concurrency,
                        prewarm = prewarm,
                        init_concurrency = init_concurrency,
                        per_request_timeout = per_request_timeout,
                        instruction_type = pl.get("type", rtype),
                        broadcast_task_id = tid,
                    )
                    await _update_task(tid, status="done", result=summary, finished=time.time())
                except Exception as e:
                    logging.exception("broadcast task failed")
                    try:
                        await _update_task(tid, status="error", error=str(e), finished=time.time())
                    except Exception:
                        logging.exception("failed to update task on error")
            try:
                asyncio.create_task(_run_broadcast(task_id, content, request_type, payload or {}))
            except Exception:
                logging.exception("failed to create background broadcast task")

            post["broadcast_task"] = task_id

        if task_id:
            post['task_id'] = task_id
            post['broadcast_task'] = task_id

        return JSONResponse({"ok": True, "post": post, "task_id": task_id})


    @agent_router.get("/posts/{post_id}")
    async def http_get_post(post_id: str):
        p = await get_post(post_id)
        if not p:
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        return JSONResponse({"ok": True, "post": p})


    # @agent_router.get("/posts/{post_id}/comments")
    # async def http_list_comments(post_id: str, limit: int = 100, offset: int = 0):
    #     comments = await list_comments(post_id, limit, offset)
    #     return JSONResponse({"ok": True, "comments": comments})

    @agent_router.get("/posts/{post_id}/comments")
    async def http_list_comments(post_id: str, parent_id: Optional[str] = None, limit: int = 100, offset: int = 0):
        """Если parent_id not provided -> возвращает корневые (parent_id IS NULL).
        Если parent_id provided -> возвращает прямых детей этого комментария.
        Для получения всех комментариев передайте parent_id='*' (не рекомендуется).
        """
        if parent_id == "" or parent_id == "null":
            parent_id = None

        comments = await list_comments(post_id, limit=limit, offset=offset, parent_id=(parent_id if parent_id != '*' else '*'))
        return JSONResponse({"ok": True, "comments": comments})
    
    @agent_router.get("/posts/{post_id}/comments_tree")
    async def http_list_comments_tree(post_id: str):
        """Возвращает дерево комментариев для post_id: список корней с children[].
        Для большого числа комментариев этот endpoint может быть тяжёлым.
        """
        flat = await list_all_comments(post_id)
        tree = build_comment_tree(flat)
        return JSONResponse({"ok": True, "comments": tree})
    

    @agent_router.post("/posts/{post_id}/comments")
    async def http_create_comment(post_id: str, payload: Dict[str, Any], request: Request):
        text = str(payload.get("text","")).strip()
        if not text:
            return JSONResponse({"ok": False, "error": "empty"}, status_code=400)
        
        parent_id = payload.get("parent_id") or None
        author_id = getattr(request.state, "user_id", None)
        author_name = payload.get("author_name") or None

        c = await create_comment(
            post_id = post_id,
            author_id = author_id,
            author_name = author_name,
            text = text,
            parent_id = parent_id
        )
        return JSONResponse({"ok": True, "comment": c})


    @agent_router.post("/comments/{comment_id}/reaction")
    async def http_toggle_comment_reaction(comment_id: str, payload: Dict[str,Any], request: Request):
        user_id = getattr(request.state, "user_id", None)
        if not user_id:
            return JSONResponse({"ok": False, "error": "auth_required"}, status_code=401)

        reaction = int(payload.get("reaction", 0))
        if reaction not in (1, -1):
            return JSONResponse({"ok": False, "error": "invalid_reaction"}, status_code=400)

        try:
            res = await toggle_comment_reaction(comment_id, user_id, reaction)
        except Exception:
            logging.exception("toggle_comment_reaction failed for %s", comment_id)
            return JSONResponse({"ok": False, "error": "internal_error"}, status_code=500)

        # broadcast update for UI if WS dispatcher available
        try:
            await WSCONN_DISPATCH.send_agent_message(
                agent_id = str("global-broadcast"),
                payload = {
                    "type": "comment_reaction_updated",
                    "comment_id": comment_id,
                    "user_id": user_id,
                    "reaction": reaction,
                    "like_count": res.get("like_count"),
                    "dislike_count": res.get("dislike_count")
                }
            )
        except Exception:
            logging.exception("Failed to broadcast comment_reaction_updated")

        return JSONResponse({"ok": True, **res})


    @agent_router.post("/posts/{post_id}/reaction")
    async def http_toggle_reaction(post_id: str, payload: Dict[str,Any], request: Request):
        user_id = getattr(request.state, "user_id", None)
        if not user_id:
            return JSONResponse({"ok": False, "error": "auth_required"}, status_code=401)
        
        reaction = int(payload.get("reaction", 0))
        if reaction not in (1, -1):
            return JSONResponse({"ok": False, "error": "invalid_reaction"}, status_code=400)
        
        res = await toggle_reaction(post_id, user_id, reaction)

        try:
            await WSCONN_DISPATCH.send_agent_message(
                agent_id = str("global-broadcast"),
                payload = {
                    "type": "reaction_updated",
                    "post_id": post_id,
                    "user_id": user_id,
                    "reaction": reaction,
                    "like_count": res.get("like_count"),
                    "dislike_count": res.get("dislike_count")
                }
            )
        except Exception:
            logging.exception("Failed to broadcast reaction_updated from http_toggle_reaction")

        return JSONResponse({"ok": True, **res})

    
    @agent_router.delete("/posts/{post_id}")
    async def http_delete_post(post_id: str, request: Request):
        """Удалить пост и связанные комментарии/реакции.
        Права: автор поста или админ (request.state.is_admin).
        Возвращает {"ok": True, "post_id": ...} или соответствующий error.
        """
        try:
            post_obj = await get_post(post_id)
        except Exception:
            logging.exception("http_delete_post: get_post failed for %s", post_id)
            return JSONResponse({"ok": False, "error": "internal_error"}, status_code=500)

        if not post_obj:
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)

        # выполняем удаление
        try:
            deleted = await delete_post(post_id)
        except Exception:
            logging.exception("http_delete_post: delete_post raised for %s", post_id)
            return JSONResponse({"ok": False, "error": "delete_failed"}, status_code=500)

        if not deleted:
            return JSONResponse({"ok": False, "error": "not_found_or_not_deleted"}, status_code=404)

        # уведомляем WS клиентов
        try:
            task_id = post_obj.get("broadcast_task") or post_obj.get("task_id")
            await WSCONN_DISPATCH.send_agent_message(
                agent_id = str("global-broadcast"),
                payload = {
                    "type": "post_deleted",
                    "post_id": post_id,
                    "task_id": task_id,
                    # "deleted_by": user_id,
                    "deleted_at": datetime.now(timezone.utc).isoformat()
                }
            )
        except Exception:
            logging.exception("http_delete_post: failed to notify ws about deletion for %s", post_id)

        return JSONResponse({"ok": True, "post_id": post_id})




    @agent_router.post("/posts/media/upload")
    async def upload_post_media(file: UploadFile = File(...)):
        
        orig_name = file.filename or "file"
        ext = os.path.splitext(orig_name)[1].lower()
        unique = uuid.uuid4().hex
        max_size = 100 * 1024 * 1024
        content_type = file.content_type or ""
        logging.info("upload_post_media: filename=%s content_type=%s", orig_name, content_type)

        safe_orig = sanitize_filename(orig_name)
        final_name = f"{unique}_{safe_orig}"
        final_path = os.path.join(BASE_UPLOAD, final_name)
        tmp_path = final_path + ".part"

        # Image
        try:
            if content_type.startswith("image/") and ext not in (".svg", ".svgz"):
                data = await file.read()
                if len(data) > max_size:
                    return JSONResponse({"ok": False, "detail": "File too large"}, status_code=400)
                
                unique_jpg_name = f"{unique}_{os.path.splitext(safe_orig)[0]}.jpg"
                final_jpg_path = os.path.join(BASE_UPLOAD, unique_jpg_name)
                tmp_jpg_path = final_jpg_path + ".part"
                
                loop = asyncio.get_running_loop()
                def process_image_bytes(data, out_tmp_path):
                    img = Image.open(BytesIO(data)).convert("RGB")
                    img.save(out_tmp_path, "JPEG", quality=85)

                try:
                    await loop.run_in_executor(executor, process_image_bytes, data, tmp_jpg_path)
                    os.replace(tmp_jpg_path, final_jpg_path)
                    final_name = unique_jpg_name
                except Exception:
                    async with aiofiles.open(tmp_jpg_path, "wb") as out_f:
                        await out_f.write(data)
                    os.replace(tmp_jpg_path, final_jpg_path)
                    final_name = unique_jpg_name
            else:
                size = 0
                async with aiofiles.open(tmp_jpg_path, "wb") as out_f:
                    while True:
                        chunk = await file.read(1024 * 1024)
                        if not chunk:
                            break
                        size += len(chunk)
                        if size > max_size:
                            await out_f.close()
                            try: os.remove(tmp_jpg_path)
                            except Exception: pass
                            return JSONResponse({"ok": False, "detail": "File too large"}, status_code=400)
                        await out_f.write(chunk)
                os.replace(tmp_jpg_path, final_jpg_path)
                try: 
                    await file.close()
                except Exception: 
                    pass
        except HTTPException:
            raise
        except Exception as e:
            try: 
                os.remove(tmp_jpg_path)
            except Exception: 
                pass
            logging.exception("upload_post_media failed")
            return JSONResponse({"ok": False, "detail": str(e)}, status_code=500)

        url = f"/uploads_posts/posts/{final_name}"
        logging.info("upload_post_media done: %s -> %s", orig_name, url)
        logging.info("Saved file on disk: %s", final_path)

        return JSONResponse({"ok": True, "url": url, "name": orig_name})


    @agent_router.get("/uploads_posts/posts/{filename:path}")
    async def serve_post_media(filename: str, request: Request):
        path = os.path.join(BASE_UPLOAD, filename)
        logging.info("serve_post_media: filename=%r path=%r exists=%r", filename, path, os.path.exists(path))

        if not os.path.exists(path):
            raise HTTPException(status_code=404, detail="Not found")
        
        ext = os.path.splitext(filename)[1].lower()
        media_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return FileResponse(
            path, 
            media_type = media_type, 
            headers = { "Access-Control-Allow-Origin": "*" }
        )
        
    return agent_router

