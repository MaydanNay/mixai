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
        """Принимает расширённый payload. 
        Собирает детальный config агента и сохраняет.
        """
        try:
            agent_id = str(uuid4())
            business_id = str(uuid4())
            agent_name = str(payload.get("agent_name", "")).strip()
            if not agent_name:
                return JSONResponse({"ok": False, "error": "agent_name required"}, status_code=400)

            display_name = payload.get("display_name") or agent_name
            declaration = str(payload.get("declaration") or "").strip()
            if not declaration:
                declaration = "Я - виртуальный помощник. У меня есть личность, но я не человек."

            profile_in = payload.get("profile") or {}
            tech_in = payload.get("tech") or {}

            def to_list(v, sep=','):
                if v is None: return []
                if isinstance(v, list): return v
                if isinstance(v, str):
                    if '\n' in v and sep == '\n': return [s.strip() for s in v.split('\n') if s.strip()]
                    return [s.strip() for s in v.split(sep) if s.strip()]
                return [v]

            cfg_profile = {
                # идентификация/био
                "age": profile_in.get("age"),
                "age_range": profile_in.get("age_range"),
                "birth_year": profile_in.get("birth_year"),
                "place_of_origin": profile_in.get("place_of_origin"),
                "residence": profile_in.get("residence"),
                "education": to_list(profile_in.get("education", [])),
                "occupation_history": to_list(profile_in.get("occupation_history", []), sep='\n'),
                "current_occupation": profile_in.get("current_occupation"),
                "major_events": profile_in.get("major_events"),

                # навыки
                "expertise": to_list(profile_in.get("expertise", [])),
                "hard_skills": to_list(profile_in.get("hard_skills", [])),
                "soft_skills": to_list(profile_in.get("soft_skills", [])),
                "languages": to_list(profile_in.get("languages", [])),

                # ценности/цели
                "core_values": to_list(profile_in.get("core_values", [])),
                "motivations": profile_in.get("motivations"),
                "short_goals": profile_in.get("short_goals"),
                "long_goals": profile_in.get("long_goals"),
                "daily_routine": profile_in.get("daily_routine"),

                # стиль общения
                "personality": profile_in.get("personality") or "",
                "tone": profile_in.get("tone") or "concise",
                "verbosity": profile_in.get("verbosity") or "medium",
                "humor_style": profile_in.get("humor_style") or "",
                "sentence_length": profile_in.get("sentence_length") or "medium",
                "use_emojis": bool(profile_in.get("use_emojis")),
                "preferred_greeting": profile_in.get("preferred_greeting"),
                "signoff": profile_in.get("signoff"),
                "quirks": to_list(profile_in.get("quirks", [])),

                # шаблоны
                "sample_greetings": to_list(profile_in.get("sample_greetings", []), sep='\n'),
                "sample_refusals": to_list(profile_in.get("sample_refusals", []), sep='\n'),
                "fallback_phrases": to_list(profile_in.get("fallback_phrases", []), sep='\n'),
                "conflict_response": profile_in.get("conflict_response"),

                # память и приватность
                "memory_keys": to_list(profile_in.get("memory_keys", [])),
                "memory_expiry_days": int(profile_in.get("memory_expiry_days") or 90),
                "privacy_rules": to_list(profile_in.get("privacy_rules", []), sep='\n'),
                "refusal_rules": to_list(profile_in.get("refusal_rules", []), sep='\n'),
                "data_rules": profile_in.get("data_rules"),

                # интеграции
                "preferred_channels": to_list(profile_in.get("preferred_channels", [])),
                "allowed_tools": to_list(profile_in.get("allowed_tools", [])),
                "tool_use_policy": profile_in.get("tool_use_policy"),
                "allowed_sources": to_list(profile_in.get("allowed_sources", [])),

                # маркетинг
                "target_audience": profile_in.get("target_audience"),
                "usps": to_list(profile_in.get("usps", [])),
                "pain_points": to_list(profile_in.get("pain_points", [])),

                # доп.
                "favorite_topics": to_list(profile_in.get("favorite_topics", [])),
                "disliked_topics": to_list(profile_in.get("disliked_topics", [])),
                "seed_dialogues": to_list(profile_in.get("seed_dialogues", []), sep='\n'),
                "training_links": to_list(profile_in.get("training_links", []), sep='\n'),
                "legal_disclaimers": profile_in.get("legal_disclaimers"),
                "persona_notes": profile_in.get("persona_notes"),
            }

            cfg = {
                "agent_id": agent_id,
                "business_id": business_id,
                "agent_name": agent_name,
                "display_name": display_name,
                "preferred_name": payload.get("preferred_name"),
                "pronouns": payload.get("pronouns"),
                "avatar": payload.get("avatar"),
                "declaration": declaration,
                "agent_role": payload.get("agent_role") or "assistant",
                "profile": cfg_profile,
                "tech": {
                    "max_response_tokens": int(tech_in.get("max_response_tokens") or 800),
                    "default_temperature": float(tech_in.get("default_temperature") or 0.2),
                    "default_top_p": float(tech_in.get("default_top_p") or 1.0),
                    "reply_timeout_seconds": int(tech_in.get("reply_timeout_seconds") or 30),
                    "timezone": tech_in.get("timezone") or "UTC",
                    "locale": tech_in.get("locale") or "ru_RU",
                    "date_format": tech_in.get("date_format") or "DD.MM.YYYY",
                    "currency": tech_in.get("currency")
                },
                "created_at": int(time.time())
            }

            # Дополнительная валидация безопасности: запрет на сохранение чувствительных личных данных в persona_notes
            persona_notes = cfg_profile.get("persona_notes") or ""
            if isinstance(persona_notes, str) and ("ssn" in persona_notes.lower() or "passport" in persona_notes.lower()):
                logging.warning("persona_notes contains sensitive terms; stripping")
                cfg_profile["persona_notes"] = ""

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
