# src/modules/clients/community_agents/start.py

import time
import uuid
import json
import asyncio
import logging
from typing import Dict, Any, List
from fastapi import Depends, APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from src.modules.clients.community_agents.dispatch_community import DispatchCommunity

# Храним задачи (task_id -> status info)
TASKS: Dict[str, Dict[str, Any]] = {}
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
            channel = None,
            manager = None,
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
        """payload ожидает:
            - content: str (обязательный)
            - concurrency: int (опционально)
            - prewarm: bool (опционально)
        Возвращает summary с подсчётом positive/negative/neutral/errors и деталями.
        """
        content = str(payload.get("content", "")).strip()
        if not content:
            return JSONResponse({"ok": False, "error": "content_required"}, status_code=400)

        concurrency = int(payload.get("concurrency", 30))
        prewarm = bool(payload.get("prewarm", True))
        thread_id = str(uuid.uuid4())

        # Создаём dispatch
        dispatch = get_global_dispatch()

        try:
            summary = await dispatch.broadcast_user_message(
                thread_id = thread_id,
                content = content,
                images = None,
                files = None,
                project_id = None,
                concurrency = concurrency,
                prewarm = prewarm,
                init_concurrency = int(payload.get("init_concurrency", 10)),
                per_request_timeout = int(payload.get("per_request_timeout", 60))
            )

            # summary.results теперь содержит списки словарей от dispatch_user_message
            total = summary.get("total", 0)
            positive = negative = neutral = errors = 0
            details = []

            for r in summary.get("results", []):
                if not r.get("ok"):
                    errors += 1
                    details.append({"agent_id": r.get("agent_id"), "ok": False, "error": r.get("error")})
                    continue

                reaction = r.get("reaction", "neutral")
                if reaction == "positive":
                    positive += 1
                elif reaction == "negative":
                    negative += 1
                else:
                    neutral += 1

                details.append({
                    "agent_id": r.get("agent_id"),
                    "agent_name": r.get("agent_name"),
                    "ok": True,
                    "reaction": reaction,
                    "response_text": (r.get("response_text") or "")[:1000]
                })

            out = {
                "total": total,
                "positive": positive,
                "negative": negative,
                "neutral": neutral,
                "errors": errors,
                "details": details
            }
            return JSONResponse({"ok": True, "summary": out})
        except Exception as e:
            logging.exception("broadcast_message failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)



    @agent_router.get("/task/{task_id}")
    async def get_task(task_id: str):
        info = TASKS.get(task_id)
        if not info:
            return JSONResponse({"error": "task_not_found"}, status_code=404)
        return JSONResponse(info)

    return agent_router