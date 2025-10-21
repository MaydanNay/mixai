# src/modules/clients/community_agents/tasks.py

import time
import uuid
import asyncio
import logging
from typing import Dict, Any

from src.modules.clients.community_agents.ws import WSCONN_DISPATCH
from src.modules.clients.community_agents.dispatch_community import DispatchCommunity

# task storage
TASKS: Dict[str, Dict[str, Any]] = {}
TASKS_LOCK = asyncio.Lock()
TASKS_TTL = 60 * 60 * 24
_GLOBAL_DISPATCH: DispatchCommunity | None = None
_BACKGROUND_MANAGER: asyncio.Task | None = None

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
            manager = WSCONN_DISPATCH,
            max_agents = 300,
            cleanup_interval = 2000,
        )
    return _GLOBAL_DISPATCH


async def _periodic_tasks_cleaner(interval: int = 60 * 60):
    try:
        while True:
            await asyncio.sleep(interval)
            await _clean_old_tasks()
    except asyncio.CancelledError:
        return
    except Exception:
        logging.exception("Tasks cleaner failed")


async def _background_manager():
    dispatch = get_global_dispatch()
    while True:
        cleanup_task = asyncio.create_task(dispatch.cleanup_community_agents())
        cleaner_task = asyncio.create_task(_periodic_tasks_cleaner())
        try:
            await asyncio.gather(cleanup_task, cleaner_task)
        except asyncio.CancelledError:
            for t in (cleanup_task, cleaner_task):
                if not t.done():
                    t.cancel()
            await asyncio.gather(cleanup_task, cleaner_task, return_exceptions=True)
            raise
        except Exception:
            logging.exception("Background worker crashed — restarting both in 1s")
            for t in (cleanup_task, cleaner_task):
                if not t.done():
                    t.cancel()
            await asyncio.gather(cleanup_task, cleaner_task, return_exceptions=True)
            await asyncio.sleep(1)


async def start_global_dispatch_background_task():
    global _BACKGROUND_MANAGER
    if _BACKGROUND_MANAGER is None or _BACKGROUND_MANAGER.done():
        _BACKGROUND_MANAGER = asyncio.create_task(_background_manager())
        logging.info("Started global dispatch background manager")
    return _BACKGROUND_MANAGER


async def stop_global_dispatch_background_task():
    global _BACKGROUND_MANAGER
    if _BACKGROUND_MANAGER:
        _BACKGROUND_MANAGER.cancel()
        await asyncio.gather(_BACKGROUND_MANAGER, return_exceptions=True)
        _BACKGROUND_MANAGER = None
        logging.info("Stopped global dispatch background manager")
