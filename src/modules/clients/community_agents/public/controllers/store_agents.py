# src/modules/clients/community_agents/start.py

import time
import uuid
import json
import asyncio
import logging
from agents import Runner
from typing import Dict, Any, List
from fastapi import Depends, APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from src.modules.clients.community_agents.agent import AI_agents
from src.modules.clients.community_agents.agent_orda import AgentManager
from src.modules.clients.community_agents.create_agents import create_agent
from src.modules.clients.community_agents.dispatch_community import DispatchCommunity
from src.modules.clients.community_agents.agent_store_sqlite import get_agent_config_sync

# Храним задачи (task_id -> status info)
TASKS: Dict[str, Dict[str, Any]] = {}


def store_agents_router(agent_router: APIRouter, templates) -> APIRouter:
    @agent_router.get("/store/agents/create", response_class=HTMLResponse)
    async def new_agent_page(request: Request):
        return templates.TemplateResponse("new-agents.html", {"request": request})


    @agent_router.post("/store/agents/create")
    async def create_agent_endpoint(payload: Dict[str, Any]) -> JSONResponse:
        """Ожидает json: { agent_id?, business_id, agent_name, agent_role }
        Если agent_id не передан, сгенерирует UUID на сервере.
        Возвращает JSON (create_agent возвращает JSON-string, парсим).
        """
        try:
            agent_id = str(payload.get("agent_id") or uuid.uuid4())
            business_id = payload.get("business_id")
            agent_name = payload.get("agent_name")
            agent_role = payload.get("agent_role")

            if not (business_id and agent_name and agent_role):
                return JSONResponse({"ok": False, "error": "business_id, agent_name and agent_role required"}, status_code=400)

            resp_text = create_agent(agent_id=agent_id, business_id=str(business_id), agent_name=str(agent_name), agent_role=str(agent_role))
            try:
                resp = json.loads(resp_text)
            except Exception:
                resp = {"ok": False, "error": "invalid response from create_agent", "raw": resp_text}

            # attach saved config if created
            if resp.get("ok"):
                saved = get_agent_config_sync(agent_id, business_id) or {}
                resp["agent_saved"] = saved

            return JSONResponse(resp)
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
            concurrency = int(payload.get("concurrency") or 5)

            # Создаём управляющего агента (он уже зарегистрирован, tools include create_agent in AI_agents.agents_setup)
            manager = AI_agents(agent_id=manager_agent_id, business_id=manager_business_id, customer_id=None)
            try:
                await asyncio.wait_for(manager.ensure_initialized(), timeout=30)
            except Exception:
                logging.exception("manager.ensure_initialized failed")
                return JSONResponse({"ok": False, "error": "failed to initialize manager agent"}, status_code=500)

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