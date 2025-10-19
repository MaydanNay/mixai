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
    get_agent_config, upsert_agent_config, list_agent_configs, delete_agent_config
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

            declaration = "Я - виртуальный помощник. У меня есть личность, но я не человек."

            profile_in = payload.get("profile") or {}

            def to_list(v, sep=','):
                if v is None: return []
                if isinstance(v, list): return v
                if isinstance(v, str):
                    if '\n' in v and sep == '\n': return [s.strip() for s in v.split('\n') if s.strip()]
                    return [s.strip() for s in v.split(sep) if s.strip()]
                return [v]

            # helper: safe numeric parse
            def to_number(v, default=None):
                try:
                    if v is None or v == "": return default
                    return float(v)
                except Exception:
                    return default

            # financial section: для оценки бюджета и реакции на цену
            fin = profile_in.get("financial") or {}

            # поддерживаем оба формата: прямные поля или flat поля из формы
            income_monthly = to_number(fin.get("income_monthly") or profile_in.get("income_monthly"))
            expenses_monthly = to_number(fin.get("expenses_monthly") or profile_in.get("expenses_monthly"))
            expenses_breakdown = fin.get("expenses_breakdown") or profile_in.get("expenses_breakdown") or {}
            if isinstance(expenses_breakdown, str):
                try:
                    parts = [p.strip() for p in expenses_breakdown.split(',') if p.strip()]
                    d = {}
                    for p in parts:
                        if ':' in p:
                            k,v = p.split(':',1)
                            d[k.strip()] = float(v.strip())
                    expenses_breakdown = d
                except Exception:
                    expenses_breakdown = {}

            savings_rate = to_number(fin.get("savings_rate") or profile_in.get("savings_rate"), default=0.0)
            debt_total = to_number(fin.get("debt_total") or profile_in.get("debt_total"), default=0.0)
            credit_score_sim = int(to_number(fin.get("credit_score_sim") or profile_in.get("credit_score_sim") or 0))
            budget_for_product = to_number(fin.get("budget_for_product") or profile_in.get("budget_for_product"))

            # вычисляем disposable и budget, если не предоставлены
            disposable_income = None
            if income_monthly is not None and expenses_monthly is not None:
                disposable_income = max(0.0, income_monthly - expenses_monthly)

            # базовый price_sensitivity вычисляем по простому правилу: больше долг -> выше чувствительность
            price_sensitivity = min(1.0, max(0.0, (debt_total / max(1.0, income_monthly or 1.0)) * 0.5))

            if budget_for_product is None:
                # простое эмпирическое правило: часть disposable уходит на покупки, зависит от savings_rate и price_sensitivity
                if disposable_income is not None:
                    k = 0.4 * (1.0 - (savings_rate or 0.0)) * (1.0 - price_sensitivity)
                    budget_for_product = round(disposable_income * k, 2)
                else:
                    budget_for_product = None

            financial = {
                "income_monthly": income_monthly,
                "income_type": fin.get("income_type") or profile_in.get("income_type"),
                "income_sources": to_list(fin.get("income_sources") or profile_in.get("income_sources")),
                "expenses_monthly": expenses_monthly,
                "expenses_breakdown": expenses_breakdown,
                "disposable_income": disposable_income,
                "savings_rate": savings_rate,
                "debt_total": debt_total,
                "credit_score_sim": credit_score_sim,
                "financial_shock_resilience_months": None,
                "budget_for_product": budget_for_product,
                "price_sensitivity": price_sensitivity
            }

            # behavioral section: для моделирования реакции на офферы
            beh = profile_in.get("behavioral") or {}
            behavioral = {
                "purchase_frequency": beh.get("purchase_frequency") or profile_in.get("purchase_frequency"),
                "avg_order_value": to_number(beh.get("avg_order_value") or profile_in.get("avg_order_value")),
                "preferred_channels": to_list(beh.get("preferred_channels") or profile_in.get("preferred_channels")),
                "decision_time_days": int(to_number(beh.get("decision_time_days") or profile_in.get("decision_time_days") or 0)),
                "brand_loyalty": float(to_number(beh.get("brand_loyalty") or profile_in.get("brand_loyalty") or 0.0)),
                "trust_level": float(to_number(beh.get("trust_level") or profile_in.get("trust_level") or 0.0)),
                "tech_savviness": int(to_number(beh.get("tech_savviness") or profile_in.get("tech_savviness") or 1)),
                "responsiveness": float(to_number(beh.get("responsiveness") or profile_in.get("responsiveness") or 0.5)),
                "peak_contact_hours": beh.get("peak_contact_hours") or profile_in.get("peak_contact_hours") or []
            }

            # demographics / family: влияет на расходы и потребности
            demo = profile_in.get("demographics") or {}

            # поддерживаем и плоские поля из формы
            household_size = int(to_number(demo.get("household_size") or profile_in.get("household_size") or 1))
            marital_status = demo.get("marital_status") or profile_in.get("marital_status") or None
            children_count = int(to_number(demo.get("children_count") or profile_in.get("children_count") or 0))
            home_owner = (demo.get("home_owner") or profile_in.get("home_owner")) in (True, "true", "True", "True")
            vehicle = (demo.get("vehicle") or profile_in.get("vehicle")) in (True, "true", "True", "True")
            commute_minutes = int(to_number(demo.get("commute_minutes") or profile_in.get("commute_minutes") or 0))

            demographics = {
                "household_size": household_size,
                "marital_status": marital_status,
                "children_count": children_count,
                "home_owner": home_owner,
                "vehicle": vehicle,
                "commute_minutes": commute_minutes,
            }

            # bio, skills и т.д.
            cfg_profile = {
                # идентификация/био
                "gender": profile_in.get("gender"),
                "birth": profile_in.get("birth"),
                "country": profile_in.get("country"),
                "city": profile_in.get("city"),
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
                "use_emojis": bool(profile_in.get("use_emojis")),
                "quirks": to_list(profile_in.get("quirks", [])),

                # добавляем новые секции
                "financial": financial,
                "behavioral": behavioral,
                "demographics": demographics,

                # доп.
                "favorite_topics": to_list(profile_in.get("favorite_topics", [])),
                "disliked_topics": to_list(profile_in.get("disliked_topics", [])),
                "persona_notes": profile_in.get("persona_notes"),
            }

            # Дополнительная валидация безопасности: запрет на сохранение чувствительных личных данных в persona_notes
            persona_notes = cfg_profile.get("persona_notes") or ""
            if isinstance(persona_notes, str) and ("ssn" in persona_notes.lower() or "passport" in persona_notes.lower()):
                logging.warning("persona_notes contains sensitive terms; stripping")
                cfg_profile["persona_notes"] = ""

            # Сохраняем конфиг в Postgres
            await upsert_agent_config(agent_id, {
                "agent_id": agent_id,
                "business_id": business_id,
                "agent_name": agent_name,
                "avatar": payload.get("avatar"),
                "declaration": declaration,
                "agent_role": payload.get("agent_role") or "assistant",
                "profile": cfg_profile,
                "created_at": int(time.time())
            })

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

            # helper: reuse small helpers from create endpoint (локально)
            def to_list(v, sep=','):
                if v is None: return []
                if isinstance(v, list): return v
                if isinstance(v, str):
                    if '\n' in v and sep == '\n': return [s.strip() for s in v.split('\n') if s.strip()]
                    return [s.strip() for s in v.split(sep) if s.strip()]
                return [v]

            def to_number(v, default=None):
                try:
                    if v is None or v == "": return default
                    return float(v)
                except Exception:
                    return default

            def parse_breakdown(raw):
                if not raw:
                    return {}
                if isinstance(raw, dict):
                    return raw
                parts = [p.strip() for p in str(raw).split(',') if p.strip()]
                d = {}
                for p in parts:
                    if ':' in p:
                        k, v = p.split(':', 1)
                        try:
                            d[k.strip()] = float(v.strip())
                        except Exception:
                            d[k.strip()] = v.strip()
                return d
            
            fin_in = profile_in.get("financial") or {}
            # allow flat fields in profile_in like in create form
            income_monthly = to_number(fin_in.get("income_monthly") or profile_in.get("income_monthly") or profile_existing.get("financial", {}).get("income_monthly"))
            expenses_monthly = to_number(fin_in.get("expenses_monthly") or profile_in.get("expenses_monthly") or profile_existing.get("financial", {}).get("expenses_monthly"))
            expenses_breakdown_raw = fin_in.get("expenses_breakdown") or profile_in.get("expenses_breakdown") or profile_existing.get("financial", {}).get("expenses_breakdown")
            expenses_breakdown = parse_breakdown(expenses_breakdown_raw)
            savings_rate = to_number(fin_in.get("savings_rate") or profile_in.get("savings_rate") or profile_existing.get("financial", {}).get("savings_rate"), default=0.0)
            debt_total = to_number(fin_in.get("debt_total") or profile_in.get("debt_total") or profile_existing.get("financial", {}).get("debt_total"), default=0.0)
            credit_score_sim = int(to_number(fin_in.get("credit_score_sim") or profile_in.get("credit_score_sim") or profile_existing.get("financial", {}).get("credit_score_sim") or 0))
            budget_for_product = to_number(fin_in.get("budget_for_product") or profile_in.get("budget_for_product") or profile_existing.get("financial", {}).get("budget_for_product"))

            financial = {
                "income_monthly": income_monthly,
                "income_type": fin_in.get("income_type") or profile_in.get("income_type") or profile_existing.get("financial", {}).get("income_type"),
                "income_sources": to_list(fin_in.get("income_sources") or profile_in.get("income_sources") or profile_existing.get("financial", {}).get("income_sources")),
                "expenses_monthly": expenses_monthly,
                "expenses_breakdown": expenses_breakdown,
                "disposable_income": (None if income_monthly is None or expenses_monthly is None else max(0.0, income_monthly - expenses_monthly)),
                "savings_rate": savings_rate,
                "debt_total": debt_total,
                "credit_score_sim": credit_score_sim,
                "budget_for_product": budget_for_product,
                "price_sensitivity": min(1.0, max(0.0, (debt_total / max(1.0, income_monthly or 1.0)) * 0.5))
            }

            # ----- behavioral (flat or nested)
            beh_in = profile_in.get("behavioral") or {}
            behavioral = {
                "purchase_frequency": beh_in.get("purchase_frequency") or profile_in.get("purchase_frequency") or profile_existing.get("behavioral", {}).get("purchase_frequency"),
                "avg_order_value": to_number(beh_in.get("avg_order_value") or profile_in.get("avg_order_value") or profile_existing.get("behavioral", {}).get("avg_order_value")),
                "preferred_channels": to_list(beh_in.get("preferred_channels") or profile_in.get("preferred_channels") or profile_existing.get("behavioral", {}).get("preferred_channels")),
                "decision_time_days": int(to_number(beh_in.get("decision_time_days") or profile_in.get("decision_time_days") or profile_existing.get("behavioral", {}).get("decision_time_days") or 0)),
                "brand_loyalty": float(to_number(beh_in.get("brand_loyalty") or profile_in.get("brand_loyalty") or profile_existing.get("behavioral", {}).get("brand_loyalty") or 0.0)),
                "trust_level": float(to_number(beh_in.get("trust_level") or profile_in.get("trust_level") or profile_existing.get("behavioral", {}).get("trust_level") or 0.0)),
                "tech_savviness": int(to_number(beh_in.get("tech_savviness") or profile_in.get("tech_savviness") or profile_existing.get("behavioral", {}).get("tech_savviness") or 1)),
                "responsiveness": float(to_number(beh_in.get("responsiveness") or profile_in.get("responsiveness") or profile_existing.get("behavioral", {}).get("responsiveness") or 0.5)),
                "peak_contact_hours": to_list(beh_in.get("peak_contact_hours") or profile_in.get("peak_contact_hours") or profile_existing.get("behavioral", {}).get("peak_contact_hours"))
            }

            # ----- demographics
            dem_in = profile_in.get("demographics") or {}
            household_size = int(to_number(dem_in.get("household_size") or profile_in.get("household_size") or profile_existing.get("demographics", {}).get("household_size") or 1))
            marital_status = dem_in.get("marital_status") or profile_in.get("marital_status") or profile_existing.get("demographics", {}).get("marital_status")
            children_count = int(to_number(dem_in.get("children_count") or profile_in.get("children_count") or profile_existing.get("demographics", {}).get("children_count") or 0))
            home_owner = (dem_in.get("home_owner") or profile_in.get("home_owner") or profile_existing.get("demographics", {}).get("home_owner")) in (True, "true", "True", "True")
            vehicle = (dem_in.get("vehicle") or profile_in.get("vehicle") or profile_existing.get("demographics", {}).get("vehicle")) in (True, "true", "True", "True")
            commute_minutes = int(to_number(dem_in.get("commute_minutes") or profile_in.get("commute_minutes") or profile_existing.get("demographics", {}).get("commute_minutes") or 0))

            demographics = {
                "household_size": household_size,
                "marital_status": marital_status,
                "children_count": children_count,
                "home_owner": home_owner,
                "vehicle": vehicle,
                "commute_minutes": commute_minutes
            }
            
            # ----- build final cfg_profile (take from profile_in when present, else fallback to existing)
            def pick(k, default=None):
                return profile_in.get(k, profile_existing.get(k, default))

            cfg_profile = {
                "gender": pick("gender"),
                "age": pick("age"),
                "birth": pick("birth"),
                "country": pick("country"),
                "city": pick("city"),
                "education": to_list(pick("education", [])),
                "occupation_history": to_list(pick("occupation_history", []), sep='\n'),
                "current_occupation": pick("current_occupation"),
                "major_events": pick("major_events"),

                "expertise": to_list(pick("expertise", [])),
                "hard_skills": to_list(pick("hard_skills", [])),
                "soft_skills": to_list(pick("soft_skills", [])),
                "languages": to_list(pick("languages", [])),

                "core_values": to_list(pick("core_values", [])),
                "motivations": pick("motivations"),
                "short_goals": pick("short_goals"),
                "long_goals": pick("long_goals"),
                "daily_routine": pick("daily_routine"),

                "personality": pick("personality") or "",
                "tone": pick("tone") or "concise",
                "verbosity": pick("verbosity") or "medium",
                "humor_style": pick("humor_style") or "",
                "use_emojis": bool(pick("use_emojis")),
                "quirks": to_list(pick("quirks", [])),

                "financial": financial,
                "behavioral": behavioral,
                "demographics": demographics,

                "favorite_topics": to_list(pick("favorite_topics", [])),
                "disliked_topics": to_list(pick("disliked_topics", [])),
                "persona_notes": pick("persona_notes"),
            }

            cfg = dict(existing)
            cfg["agent_name"] = agent_name
            cfg["agent_role"] = agent_role
            cfg["profile"] = cfg_profile

            await upsert_agent_config(str(agent_id), cfg)
            saved = await get_agent_config(str(agent_id))
            return JSONResponse({"ok": True, "agent_saved": saved})
        except Exception as e:
            logging.exception("update_agent_endpoint failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    @agent_router.post("/store/agents/{agent_id}/delete")
    async def delete_agent_endpoint(agent_id: str):
        """Физическое удаление записи агента из БД.
        Возвращает 404 если агента нет.
        """
        try:
            existing = await get_agent_config(str(agent_id))
            if not existing:
                return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)

            await delete_agent_config(str(agent_id))
            return JSONResponse({"ok": True})
        except Exception as e:
            logging.exception("delete_agent_endpoint failed for %s", agent_id)
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
