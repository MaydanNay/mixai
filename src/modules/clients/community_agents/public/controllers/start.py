# src/modules/clients/community_agents/start.py

import time
import uuid
import json
import asyncio
import logging
from typing import Dict, Any
from fastapi import Depends, APIRouter, Request
from fastapi import WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse

from src.database.db_connection import db_conn
from src.modules.clients.community_agents.ws import WSCONN_DISPATCH
from src.modules.clients.community_agents.dispatch_community import DispatchCommunity
from src.modules.clients.community_agents.posts_repo import create_post, list_posts, get_post
from src.modules.clients.community_agents.tasks import _get_task, _set_task, _update_task, get_global_dispatch


def community_agents_router(agent_router: APIRouter, templates) -> APIRouter:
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
        except WebSocketDisconnect:
            await WSCONN_DISPATCH.disconnect_agent(websocket, dispatch_id)
        except Exception:
            logging.exception("ws_dispatch_socket exception")
            await WSCONN_DISPATCH.disconnect_agent(websocket, dispatch_id)
            raise

    @agent_router.post("/posts")
    async def http_create_post(payload: Dict[str, Any]):
        content = str(payload.get("content", "")).strip()
        if not content:
            return JSONResponse({"ok": False, "error": "content_required"}, status_code=400)

        access = payload.get("access", "public")
        request_type = payload.get("request_type", payload.get("type", "other"))
        attachments = payload.get("attachments", None)

        pid = str(uuid.uuid4())
        thread_id = str(uuid.uuid4())
        broadcast_flag = bool(payload.get("broadcast", False))
        task_id = str(uuid.uuid4()) if broadcast_flag else None

        # сохраняем пост в БД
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

            # создаём запись задачи
            try:
                await _set_task(task_id, {
                    "status": "running",
                    "started": time.time(),
                    "result": None,
                    "error": None
                })
            except Exception:
                logging.exception("failed to set task metadata")

            # фоновая корутина broadcast
            # async def _run_broadcast(tid: str, cont: str, rtype: str, pl: Dict[str, Any]):
            #     try:
            #         dispatch = get_global_dispatch()
            #         summary = await dispatch.broadcast_user_message(
            #             thread_id = thread_id,
            #             content = cont,
            #             images = pl.get("images"),
            #             files = pl.get("files"),
            #             project_id = pl.get("project_id"),
            #             concurrency = concurrency,
            #             prewarm = prewarm,
            #             init_concurrency = init_concurrency,
            #             per_request_timeout = per_request_timeout,
            #             instruction_type = pl.get("type", rtype),
            #             broadcast_task_id = tid,
            #         )
            #         await _update_task(tid, status="done", result=summary, finished=time.time())
            #     except Exception as e:
            #         logging.exception("broadcast task failed")
            #         try:
            #             await _update_task(tid, status="error", error=str(e), finished=time.time())
            #         except Exception:
            #             logging.exception("failed to update task on error")

            # try:
            #     asyncio.create_task(_run_broadcast(task_id, content, request_type, payload or {}))
            # except Exception:
            #     logging.exception("failed to create background broadcast task")

            post["broadcast_task"] = task_id

        return JSONResponse({"ok": True, "post": post, "task_id": task_id})


    @agent_router.get("/posts")
    async def http_list_posts(limit: int = 30, offset: int = 0):
        limit = max(1, min(200, int(limit)))
        offset = max(0, int(offset))
        posts = await list_posts(limit=limit, offset=offset)
        return JSONResponse({"ok": True, "posts": posts})

    @agent_router.get("/posts/{post_id}")
    async def http_get_post(post_id: str):
        p = await get_post(post_id)
        if not p:
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        return JSONResponse({"ok": True, "post": p})

    return agent_router
