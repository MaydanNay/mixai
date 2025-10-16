# src/modules/clients/community_agents/public/controllers/store_agents.py

import time
import uuid
import json
import asyncio
import logging
from uuid import uuid4
from agents import Runner
from typing import Dict, Any, List, Optional
from fastapi import Depends, APIRouter, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse

from src.modules.clients.community_agents.agent import AI_agents
from src.modules.clients.community_agents.agent_orda import AgentManager
from src.modules.clients.community_agents.create_agents import create_agent
from src.modules.clients.community_agents.dispatch_community import DispatchCommunity

from src.modules.clients.community_agents.agent_store_db import (
    get_agent_config, upsert_agent_config, list_agent_configs,
)

# Храним задачи (task_id -> status info)
TASKS: Dict[str, Dict[str, Any]] = {}

def store_agents_router(agent_router: APIRouter, templates) -> APIRouter:
    @agent_router.get("/store/agents/create", response_class=HTMLResponse)
    async def new_agent_page(request: Request):
        return templates.TemplateResponse("new-agents.html", {"request": request})

    @agent_router.post("/store/agents/create")
    async def create_agent_endpoint(payload: Dict[str, Any], request: Request) -> JSONResponse:
        """Ожидает json: {
            agent_name: str,
            agent_role: str,
            profile?: { personality, tastes, age, gender, notes }
        }
        Генерирует agent_id и business_id на бэке.
        """
        try:
            agent_id = str(uuid4())
            business_id = str(uuid4())
            agent_name = str(payload.get("agent_name", "")).strip()
            agent_role = str(payload.get("agent_role", "")).strip()
            if not agent_name or not agent_role:
                return JSONResponse({"ok": False, "error": "agent_name and agent_role required"}, status_code=400)

            profile = payload.get("profile") or {}
            tastes_raw = (profile.get("tastes") or "") if isinstance(profile, dict) else ""
            tastes = [t.strip() for t in str(tastes_raw).split(",") if t.strip()]

            preferred_channels_raw = profile.get("preferred_channels") or ""
            preferred_channels = [c.strip() for c in str(preferred_channels_raw).split(",") if c.strip()]

            usps_raw = profile.get("usps") or ""
            usps = [u.strip() for u in str(usps_raw).split(",") if u.strip()]

            pain_raw = profile.get("pain_points") or ""
            pain_points = [p.strip() for p in str(pain_raw).split(",") if p.strip()]

            sample_phrases_raw = profile.get("sample_phrases") or ""
            sample_phrases = [s.strip() for s in str(sample_phrases_raw).split("\n") if s.strip()]

            cfg = {
                "agent_id": agent_id,
                "business_id": business_id,
                "agent_name": agent_name,
                "agent_role": agent_role,
                "profile": {
                    "personality": (profile.get("personality") or "")[:200],
                    "tastes": tastes,
                    "age": profile.get("age"),
                    "gender": profile.get("gender"),
                    "notes": (profile.get("notes") or "")[:1000],
                    "target_audience": (profile.get("target_audience") or "")[:500],
                    "preferred_channels": preferred_channels,
                    "usps": usps,
                    "pain_points": pain_points,
                    "sample_phrases": sample_phrases
                }
            }

            # Сохраняем конфиг в Postgres
            await upsert_agent_config(agent_id, cfg)

            saved = await get_agent_config(agent_id) or {}
            return JSONResponse({"ok": True, "agent_saved": saved})
        except Exception as e:
            logging.exception("create_agent_endpoint failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)



    @agent_router.post("/agents/create_via_agent")
    async def create_agents_via_agent(payload: Dict[str, Any]):
        """payload:
        {
            "manager_agent_id": optional str, (agent that will call create_agent tool)
            "business_id": optional str,
            "agents": [ { "agent_id"?, "business_id"?, "agent_name", "agent_role" }, ... ],
            "concurrency": optional int
        }
        """
        try:
            manager_agent_id = str(payload.get("manager_agent_id") or uuid.uuid4())
            manager_business_id = payload.get("business_id") or str(uuid.uuid4())
            specs = payload.get("agents") or []
            if not isinstance(specs, list) or not specs:
                return JSONResponse({"ok": False, "error": "agents list required"}, status_code=400)
            concurrency = int(payload.get("concurrency") or 30)

            # Создаём управляющего агента
            manager = AI_agents(agent_id=manager_agent_id, business_id=manager_business_id, customer_id=None)

            sem = asyncio.Semaphore(concurrency)
            results = []

            async def _create_one(s):
                async with sem:
                    aid = str(s.get("agent_id") or uuid.uuid4())
                    bid = str(s.get("business_id") or manager_business_id)
                    name = str(s.get("agent_name", f"agent-{aid[:8]}"))
                    role = str(s.get("agent_role", "assistant"))

                    # Чёткая инструкция для агента чтобы он вызвал инструмент create_agent и вернул JSON
                    user_prompt = (
                        f"Вызови инструмент create_agent с параметрами: "
                        f"agent_id='{aid}', business_id='{bid}', agent_name='{name}', agent_role='{role}'. "
                        "Верни ТОЛЬКО JSON-строку результата инструмента."
                    )
                    try:
                        run_res = await Runner.run(manager.AI_agent, input=[{"role":"user","content": user_prompt}], context=manager.mcp_memory)
                        out = getattr(run_res, "final_output", None)
                        
                        # Попробуем распарсить JSON-строку, возвращённую инструментом
                        parsed = None
                        if isinstance(out, str):
                            try:
                                parsed = json.loads(out)
                            except Exception:
                                parsed = {"raw": out}
                        else:
                            parsed = out
                        return {"agent_id": aid, "ok": True, "result": parsed}
                    except Exception as e:
                        logging.exception("create via agent failed for %s", aid)
                        return {"agent_id": aid, "ok": False, "error": str(e)}

            tasks = [asyncio.create_task(_create_one(spec)) for spec in specs]
            if tasks:
                done = await asyncio.gather(*tasks, return_exceptions=True)
                for d in done:
                    if isinstance(d, Exception):
                        results.append({"ok": False, "error": str(d)})
                    else:
                        results.append(d)

            return JSONResponse({"ok": True, "created": len([r for r in results if r.get("ok")]), "results": results})
        except Exception as e:
            logging.exception("create_agents_via_agent failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
        


    @agent_router.get("/store/agents/list.json")
    async def list_agents_json() -> JSONResponse:
        """Возвращает JSON список сохранённых config'ов.
        Optional query param: ?business_id=...
        """
        try:
            items = await list_agent_configs()
            return JSONResponse({"ok": True, "count": len(items), "agents": items})
        except Exception as e:
            logging.exception("list_agents_json failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


    @agent_router.get("/store/agents", response_class=HTMLResponse)
    async def agents_list_page(request: Request):
        return templates.TemplateResponse("agents-list.html", {"request": request})


    @agent_router.get("/store/agents/{agent_id}.json")
    async def get_agent_json(agent_id: str):
        """Вернуть сохранённый config агента."""
        try:
            cfg = await get_agent_config(agent_id)
            if not cfg:
                return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
            return JSONResponse({"ok": True, "agent": cfg})
        except Exception as e:
            logging.exception("get_agent_json failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


    @agent_router.post("/store/agents/{agent_id}/update")
    async def update_agent_endpoint(agent_id: str, payload: Dict[str, Any]):
        """Обновить поля агента. Ожидает JSON с любыми из:
        agent_name, agent_role, profile:{personality,tastes,age,gender,notes}
        Сливает с существующим config и делает upsert.
        """
        try:
            existing = await get_agent_config(str(agent_id))
            if not existing:
                return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)

            # merge top-level fields
            agent_name = str(payload.get("agent_name") or existing.get("agent_name") or "")
            agent_role = str(payload.get("agent_role") or existing.get("agent_role") or "")

            # merge profile
            profile_existing = existing.get("profile") or {}
            profile_in = payload.get("profile") or {}

            tastes_raw = profile_in.get("tastes", profile_existing.get("tastes", "")) or ""
            if isinstance(tastes_raw, list):
                tastes = [str(t).strip() for t in tastes_raw if str(t).strip()]
            else:
                tastes = [t.strip() for t in str(tastes_raw).split(",") if t.strip()]

            profile = {
                "personality": str(profile_in.get("personality", profile_existing.get("personality", "") or ""))[:200],
                "tastes": tastes,
                "age": profile_in.get("age", profile_existing.get("age")),
                "gender": profile_in.get("gender", profile_existing.get("gender")),
                "notes": str(profile_in.get("notes", profile_existing.get("notes", "") or ""))[:1000]
            }

            cfg = dict(existing)
            cfg["agent_name"] = agent_name
            cfg["agent_role"] = agent_role
            cfg["profile"] = profile

            await upsert_agent_config(str(agent_id), cfg)
            saved = await get_agent_config(str(agent_id))
            return JSONResponse({"ok": True, "agent_saved": saved})
        except Exception as e:
            logging.exception("update_agent_endpoint failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    return agent_router
