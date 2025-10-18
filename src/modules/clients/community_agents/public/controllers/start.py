# src/modules/clients/community_agents/start.py

import time
import uuid
import json
import asyncio
import logging
from typing import Dict, Any, List
from fastapi import Depends, APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi import WebSocket, WebSocketDisconnect

from src.modules.clients.community_agents.ws import WSCONN_DISPATCH, WSCONN_UNIFIED
from src.modules.clients.chat.controllers.conn_manager import WSCONN_AGENT
from src.modules.clients.community_agents.dispatch_community import DispatchCommunity

# Храним задачи (task_id -> status info)
TASKS: Dict[str, Dict[str, Any]] = {}
TASKS_LOCK = asyncio.Lock()
TASKS_TTL = 60 * 60 * 24  # 1 день

async def _set_task(task_id: str, data: Dict[str, Any]):
    async with TASKS_LOCK:
        TASKS[task_id] = data


async def _update_task(task_id: str, **kwargs):
    async with TASKS_LOCK:
        if task_id in TASKS:
            TASKS[task_id].update(kwargs)


async def _get_task(task_id: str) -> Dict[str, Any] | None:
    async with TASKS_LOCK:
        return TASKS.get(task_id)


async def _clean_old_tasks():
    now = time.time()
    async with TASKS_LOCK:
        to_del = [tid for tid, v in TASKS.items() if v.get("finished") and (now - v["finished"]) > TASKS_TTL]
        for tid in to_del:
            TASKS.pop(tid, None)


_GLOBAL_DISPATCH: DispatchCommunity | None = None
def get_global_dispatch() -> DispatchCommunity:
    global _GLOBAL_DISPATCH
    if _GLOBAL_DISPATCH is None:
        _GLOBAL_DISPATCH = DispatchCommunity(
            business_id = None,
            business_name = "global-broadcast",
            agent_id = None,
            agent_name = "broadcast",
            access_token = None,
            channel = "ws",
            manager = WSCONN_UNIFIED,
            max_agents = 1000,
            cleanup_interval = 2000,
        )
    return _GLOBAL_DISPATCH


# Функции для регистрации в FastAPI startup/shutdown (main.py)
async def start_global_dispatch_background_task():
    dispatch = get_global_dispatch()
    if getattr(dispatch, "_cleanup_task", None) is None:
        dispatch._cleanup_task = asyncio.create_task(dispatch.cleanup_community_agents())
        dispatch._tasks_cleaner = asyncio.create_task(_periodic_tasks_cleaner())


async def stop_global_dispatch_background_task():
    dispatch = _GLOBAL_DISPATCH
    if dispatch:
        if getattr(dispatch, "_cleanup_task", None):
            try:
                dispatch._cleanup_task.cancel()
                await asyncio.gather(dispatch._cleanup_task, return_exceptions=True)
            except Exception:
                logging.exception("Failed to stop global dispatch cleanup task")
            dispatch._cleanup_task = None
        if getattr(dispatch, "_tasks_cleaner", None):
            try:
                dispatch._tasks_cleaner.cancel()
                await asyncio.gather(dispatch._tasks_cleaner, return_exceptions=True)
            except Exception:
                logging.exception("Failed to stop tasks_cleaner")
            dispatch._tasks_cleaner = None


async def _periodic_tasks_cleaner(interval: int = 60*60):
    try:
        while True:
            await asyncio.sleep(interval)
            await _clean_old_tasks()
    except asyncio.CancelledError:
        return
    except Exception:
        logging.exception("Tasks cleaner failed")


def community_agents_router(agent_router: APIRouter, templates) -> APIRouter:
    @agent_router.get("/orda", response_class=HTMLResponse)
    async def index(request: Request):
        return templates.TemplateResponse("orda.html", {"request": request})


    @agent_router.websocket("/ws/agent/{agent_id}")
    async def ws_agent_socket(websocket: WebSocket, agent_id: str):
        params = websocket.query_params
        thread_id = params.get("thread_id")
        project_id = params.get("project_id")
        try:
            await WSCONN_AGENT.connect_agent(websocket, agent_id, thread_id=thread_id, project_id=project_id)
            while True:
                data = await websocket.receive_json()
                if isinstance(data, dict) and data.get("type") == "subscribe":
                    await WSCONN_AGENT.update_subscription(agent_id, websocket, project_id=data.get("project_id"), thread_id=data.get("thread_id"))
        except WebSocketDisconnect:
            WSCONN_AGENT.disconnect_agent(websocket, agent_id)
        except Exception:
            WSCONN_AGENT.disconnect_agent(websocket, agent_id)
            raise


    @agent_router.post("/broadcast_message")
    async def broadcast_message(payload: Dict[str, Any]):
        content = str(payload.get("content", "")).strip()
        if not content:
            return JSONResponse({"ok": False, "error": "content_required"}, status_code=400)

        instruction_type = payload.get("type") or payload.get("instruction_type") 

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

        task_id = str(uuid.uuid4())
        await _set_task(task_id, {
            "status": "running",
            "started": time.time(),
            "result": None,
            "error": None
        })

        async def _run_task(tid: str, pl: Dict[str, Any]):
            try:
                dispatch = get_global_dispatch()
                summary = await dispatch.broadcast_user_message(
                    thread_id = str(uuid.uuid4()),
                    content = pl.get("content"),
                    images = None,
                    files = None,
                    project_id = None,
                    concurrency = concurrency,
                    prewarm = bool(pl.get("prewarm", True)),
                    init_concurrency = init_concurrency,
                    per_request_timeout = per_request_timeout,
                    instruction_type = pl.get("type") or pl.get("instruction_type"),
                    target_mode = bool(pl.get("target", False) or pl.get("target_mode", False))
                )
                await _update_task(tid, status="done", result=summary, finished=time.time())
            except Exception as e:
                logging.exception("broadcast task failed")
                await _update_task(tid, status="error", error=str(e), finished=time.time())

        # Запускаем задачу в фоне и возвращаем task_id сразу
        asyncio.create_task(_run_task(task_id, {"content": content, **(payload or {})}))
        return JSONResponse({"ok": True, "task_id": task_id})


    @agent_router.get("/task/{task_id}")
    async def get_task(task_id: str):
        info = await _get_task(task_id)
        if not info:
            return JSONResponse({"error": "task_not_found"}, status_code=404)
        return JSONResponse(info)


    @agent_router.websocket("/ws/dispatch/{dispatch_id}")
    async def ws_dispatch_socket(websocket: WebSocket, dispatch_id: str):
        try:
            await WSCONN_DISPATCH.connect(websocket, dispatch_id)
            while True:
                data = await websocket.receive_json()
                logging.debug("ws_dispatch_socket recv: %r", data)
        except WebSocketDisconnect:
            WSCONN_DISPATCH.disconnect(websocket, dispatch_id)
        except Exception:
            logging.exception("ws_dispatch_socket exception")
            WSCONN_DISPATCH.disconnect(websocket, dispatch_id)
            raise
