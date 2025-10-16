# src/modules/clients/community_agents/start.py

import time
import uuid
import json
import asyncio
import logging
from typing import Dict, Any, List
from fastapi import Depends, APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from src.modules.clients.community_agents.ws import WSManager
from src.modules.clients.community_agents.dispatch_community import DispatchCommunity

# Храним задачи (task_id -> status info)
TASKS: Dict[str, Dict[str, Any]] = {}
_GLOBAL_DISPATCH: DispatchCommunity | None = None

def get_global_dispatch() -> DispatchCommunity:
    global _GLOBAL_DISPATCH
    if _GLOBAL_DISPATCH is None:
        ws_manager = WSManager.get_instance() 
        _GLOBAL_DISPATCH = DispatchCommunity(
            business_id = None,
            business_name = "global-broadcast",
            agent_id = None,
            agent_name = "broadcast",
            access_token = None,
            channel = "ws",
            manager = ws_manager,
            max_agents = 1000,
            cleanup_interval = 2000,
        )

        # Запуск фоновой очистки кэша агентов
        try:
            _GLOBAL_DISPATCH._cleanup_task = asyncio.create_task(_GLOBAL_DISPATCH.cleanup_community_agents())
        except Exception:
            logging.exception("Failed to start global cleanup task")
    return _GLOBAL_DISPATCH


def community_agents_router(agent_router: APIRouter, templates) -> APIRouter:
    @agent_router.get("/orda", response_class=HTMLResponse)
    async def index(request: Request):
        return templates.TemplateResponse("orda.html", {"request": request})

    @agent_router.post("/broadcast_message")
    async def broadcast_message(payload: Dict[str, Any]):
        content = str(payload.get("content", "")).strip()
        if not content:
            return JSONResponse({"ok": False, "error": "content_required"}, status_code=400)

        task_id = str(uuid.uuid4())
        TASKS[task_id] = {
            "status": "running",
            "started": time.time(),
            "result": None,
            "error": None
        }

        async def _run_task(tid: str, pl: Dict[str, Any]):
            try:
                dispatch = get_global_dispatch()
                summary = await dispatch.broadcast_user_message(
                    thread_id = str(uuid.uuid4()),
                    content = pl.get("content"),
                    images = None,
                    files = None,
                    project_id = None,
                    concurrency = int(pl.get("concurrency", 30)),
                    prewarm = bool(pl.get("prewarm", True)),
                    init_concurrency = int(pl.get("init_concurrency", 10)),
                    per_request_timeout = int(pl.get("per_request_timeout", 60))
                )
                TASKS[tid]["status"] = "done"
                TASKS[tid]["result"] = summary
                TASKS[tid]["finished"] = time.time()
            except Exception as e:
                logging.exception("broadcast task failed")
                TASKS[tid]["status"] = "error"
                TASKS[tid]["error"] = str(e)
                TASKS[tid]["finished"] = time.time()

        # Запускаем задачу в фоне и возвращаем task_id сразу
        asyncio.create_task(_run_task(task_id, {"content": content, **(payload or {})}))
        return JSONResponse({"ok": True, "task_id": task_id})



    @agent_router.get("/task/{task_id}")
    async def get_task(task_id: str):
        info = TASKS.get(task_id)
        if not info:
            return JSONResponse({"error": "task_not_found"}, status_code=404)
        return JSONResponse(info)

    return agent_router