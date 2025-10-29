# src/modules/clients/community_agents/public/controllers/store_agents.py

import os
import re
import time
import uuid
import json
import asyncio
import logging
from typing import Dict, Any
from openai import AsyncOpenAI
from fastapi import Depends, APIRouter, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse

from src.modules.clients.community_agents.schemas.core import core_schema
from src.modules.clients.community_agents.agent_store_db import get_agent_config, upsert_agent_config, delete_agent_config

from datetime import datetime, timezone
try:
    from zoneinfo import ZoneInfo
    local_tz = ZoneInfo("Asia/Almaty")
except Exception:
    local_tz = timezone.utc

# Создаем клиента OpenAI
openai_key = os.getenv("OPENAI_KEY")
if not openai_key:
    raise ValueError("[agent.py] OPENAI_KEY не найден в .env файле!")
openai_client = AsyncOpenAI(api_key=openai_key)


def as_list(v):
    if v is None: 
        return []
    if isinstance(v, list): 
        return v
    if isinstance(v, str):
        if '\n' in v:
            return [s.strip() for s in v.split('\n') if s.strip()]
        return [s.strip() for s in v.split(',') if s.strip()]
    return [v]

def as_bool(v):
    if isinstance(v, bool): 
        return v
    if v is None: 
        return False
    return str(v).lower() in ("true", "1", "yes")


def autocreate_router(agent_router: APIRouter, templates) -> APIRouter:
    @agent_router.get("/store/agents/autocreate", response_class=HTMLResponse)
    async def autocreate_page(request: Request):
        return templates.TemplateResponse("autocreate.html", {"request": request})


    @agent_router.post("/store/agents/autocreate")
    async def autocreate_agents_via_llm(payload: Dict[str, Any]):
        """Создаёт N агентов. 
        Управляющий LLM-агент сгенерирует полные profile'ы (JSON).
        """
        try:
            count = int(payload.get("count") or 5)
            max_count = 50
            if count <= 0:
                return JSONResponse({"ok": False, "error": "count must be > 0"}, status_code=400)
            if count > max_count:
                count = max_count

            # Нынешнее время
            now = datetime.now(local_tz)
            now_human = now.strftime("%Y-%m-%d %H:%M:%S %Z%z")
            now_iso = now.isoformat()  

            criteria = payload.get("criteria") or {}
            business_id_in = payload.get("business_id")
            manager_agent_id = str(uuid.uuid4())
            manager_business_id = business_id_in or str(uuid.uuid4())
            manager_cfg = {
                "agent_id": manager_agent_id,
                "business_id": manager_business_id,
                "agent_name": "LLM-Creator",
                "agent_role": "system",
                "created_at": int(time.time()),
                "created_at_iso": now_iso
            }
            await upsert_agent_config(manager_agent_id, manager_cfg)

            # Получаем основную схему
            explanation_and_example, schema = await core_schema(count)

            # подготовим строгую инструкцию
            system_instruction = ("""
                Ты — генератор конфигураций виртуальных агентов.
                Каждая сгенерированная запись — это вымышленный, цельный и реалистичный человек: не реальная личность и не копия реального человека, но максимально приближенная. 
                Возвращай ТОЛЬКО JSON-массив длины = {count} с объектами-спецификациями агентов. (никакого текста вне JSON). 
                                  
                {explanation_and_example}
            """).replace("{count}", str(count)).replace("{now_human}", now_human).replace("{now_iso}", now_iso).replace("{explanation_and_example}", explanation_and_example)

            # Собираем user prompt, включаем критерии в виде простого списка
            criteria_lines = []
            if isinstance(criteria, dict):
                for k, v in criteria.items():
                    if v is None or v == "":
                        continue
                    criteria_lines.append(f"{k}: {v}")
            criteria_text = "\\n".join(criteria_lines) if criteria_lines else "no extra constraints"

            # Сформируем пользовательский prompt — просим массив с count элементами; кратко запросить уникальность имени
            user_prompt = (
                f"Сгенерируй {count} уникальных агентов.\n"
                f"Запрос отправлен: {now_iso}\n"
                f"Учитывай критерии:\n{criteria_text}\n"
                "Каждому агенту дай уникальное человеческое имя для agent_name и заполни все поля уникальными значениями.\n"
            )

            # ---------------- Call Responses API directly ----------------
            try:
                resp = await openai_client.responses.create(
                    model="gpt-5-nano",
                    messages=[
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": user_prompt}
                    ],
                    response_format={
                        "type": "json_schema",
                        "json_schema": schema,
                        "strict": True
                    },
                    temperature=0.0,
                    max_output_tokens=12000
                )
            except Exception as e:
                logging.exception("Responses API call failed")
                return JSONResponse({"ok": False, "error": f"responses api failed: {e}"}, status_code=500)


            # ---------------- Parse the API result robustly ----------------
            parsed = None
            parsed = getattr(resp, "output_parsed", None)
            if parsed is None:
                try:
                    if hasattr(resp, "output") and isinstance(resp.output, list) and len(resp.output) > 0:
                        fragment = resp.output[0]
                        if isinstance(fragment, dict) and "content" in fragment:
                            texts = []
                            for c in fragment["content"]:
                                if isinstance(c, dict) and c.get("type") == "output_text":
                                    texts.append(c.get("text", ""))
                            out_text = "\n".join(texts).strip()
                            if out_text:
                                try:
                                    parsed = json.loads(out_text)
                                except Exception:
                                    m = re.search(r'(\[.*\])', out_text, flags=re.S)
                                    if m:
                                        try:
                                            parsed = json.loads(m.group(1))
                                        except Exception:
                                            parsed = None
                    # fallback
                    if parsed is None and hasattr(resp, "output_text"):
                        try:
                            parsed = json.loads(resp.output_text)
                        except Exception:
                            m = re.search(r'(\[.*\])', str(resp.output_text), flags=re.S)
                            if m:
                                try:
                                    parsed = json.loads(m.group(1))
                                except Exception:
                                    parsed = None
                except Exception:
                    parsed = None

            if not isinstance(parsed, list):
                logging.error("Responses API did not return a JSON array, got: %r", parsed or resp)
                raw = getattr(resp, "raw", None) or str(resp)
                return JSONResponse({"ok": False, "error": "LLM returned non-list or unparsable JSON", "raw": raw}, status_code=500)


            # ---------------- Post-process each generated profile and save ----------------
            created = []
            for idx, item in enumerate(parsed):
                try:
                    if not isinstance(item, dict):
                        continue

                    # Нормализуем поля
                    aid = str(uuid.uuid4())
                    name = str(item.get("agent_name"))
                    role = str(item.get("agent_role"))
                    profile = item.get("profile")
                    avatar = ""

                    # Если LLM по ошибке вернул имя менеджера — пропускаем запись
                    if name.strip().lower() == "llm-creator":
                        logging.info("Skipping saving generated agent with reserved name LLM-Creator at index %s", idx)
                        continue
                    

                    dem = item.get("demographics") or {}

                    # Normalize country string properly (fix bug with trailing comma)
                    country_raw = dem.get("country") or ""
                    country_norm = str(country_raw).strip()
                    country = country_norm.lower()

                    # Simple currency by country mapping (extend as needed)
                    if country in ("kazakhstan", "kz", "казахстан"):
                        currency = "KZT"
                    elif country in ("russia", "ru", "россия"):
                        currency = "RUB"
                    else:
                        currency = fin.get("currency") or "USD"
                    
                    cfg_demographics = {
                        "gender": dem.get("gender"),
                        "birth": dem.get("birth"),
                        "age": dem.get("age"),
                        "country": country_norm,
                        "region": dem.get("region"),
                        "city": dem.get("city"),
                        "timezone": dem.get("timezone"),
                        "marital_status": dem.get("marital_status"),
                        "children_count": dem.get("children_count"),
                        "education_level": dem.get("education_level"),
                        "hobbies": dem.get("hobbies"),
                        "home_owner": dem.get("home_owner"),
                        "vehicle": dem.get("vehicle"),
                        "family_tree": dem.get("family_tree"),
                    }
                
                    psy = item.get("psychology") or {}
                    personality = psy.get("personality")
                    cfg_psychology = {
                        "religion": psy.get("religion"),
                        "worldview": psy.get("worldview"),
                        "core_values": psy.get("core_values"),
                        "moral_principles": psy.get("moral_principles"),
                        "self_concept": psy.get("self_concept"),
                        "fears": psy.get("fears"),
                        "dream": psy.get("dream"),
                        "motivations": psy.get("motivations"),
                        "achievements": psy.get("achievements"),
                        "character": psy.get("character"),
                        "temperament": psy.get("temperament"),

                        "personality": {
                            "big5": personality.get("big5"),
                            "values": personality.get("values"),
                            "disadvantages": personality.get("disadvantages"),
                        },
                        
                        "advantages": psy.get("advantages"),
                        "disadvantages": psy.get("disadvantages"),
                    }

                    phy_h = item.get("physical_health") or {}
                    cfg_physical_health = {
                        "height_cm": phy_h.get("height_cm"),
                        "weight_kg": phy_h.get("religion"),
                        "hair_growth": phy_h.get("religion"),
                        "disabilities": phy_h.get("religion"),
                        "chronic_conditions": phy_h.get("religion"),
                        "healthy_habits": phy_h.get("religion"),
                        "bad_habits": phy_h.get("religion"),
                    }
                







                    fin = item.get("financial") or {}

                    # Financial: compute simple derived fields and cap expenses if needed
                    income_monthly = fin.get("income_monthly")
                    expenses = fin.get("expenses_monthly")
                    try:
                        income_n = float(income_monthly) if income_monthly is not None else None
                    except Exception:
                        income_n = None
                    try:
                        expenses_n = float(expenses) if expenses is not None else None
                    except Exception:
                        expenses_n = None

                    validation_issues = []
                    if income_n is not None and expenses_n is not None:
                        if expenses_n > income_n * 1.5:
                            expenses_n = round(income_n * 1.5, 2)
                            validation_issues.append("expenses_monthly capped to income_monthly * 1.5")

                    savings_rate = fin.get("savings_rate")
                    if savings_rate is None and income_n is not None and expenses_n is not None and income_n != 0:
                        try:
                            savings_rate = round((income_n - expenses_n) / income_n, 3)
                        except Exception:
                            savings_rate = None

                    # Минимальная сумма сбережений
                    min_savings_amount = income_n * savings_rate

                    # Дискреционный бюджет
                    monthly_debt_payment = fin.get("monthly_debt_payment")
                    discretionary_budget = income_n - expenses_n - monthly_debt_payment - min_savings_amount

                    # Доля дискретного бюджета, которую склонен потратить на продукт
                    # budget_for_product = min(discretionary_budget * budget_product_share, discretionary_budget)

                    # financial_shock_resilience_months = (savings_amount * months_saved) / expenses_monthly
                    debt_total = fin.get("debt_total")
                    debt_to_income_ratio = debt_total / income_n

                    cfg_financial = {
                        "currency": currency,
                        "income_monthly": income_n,
                        "income_type": fin.get("income_type"),
                        "income_sources": as_list(fin.get("income_sources", [])),
                        "expenses_monthly": expenses_n,
                        "expenses_breakdown": fin.get("expenses_breakdown") or {},
                        "savings_rate": savings_rate,
                        "debt_total": fin.get("debt_total") or 0,
                        "credit_score_sim": fin.get("credit_score_sim"),
                        "budget_for_product": fin.get("budget_for_product"),
                        "price_sensitivity": fin.get("price_sensitivity"),
                        "financial_shock_resilience_months": fin.get("financial_shock_resilience_months")
                    }


                    beh = item.get("behavioral") or {}
                    cfg_behavioral = {
                        "purchase_frequency": beh.get("purchase_frequency"),
                        "avg_order_value": beh.get("avg_order_value"),
                        "preferred_channels": as_list(beh.get("preferred_channels", [])),
                        "decision_time_days": beh.get("decision_time_days"),
                        "brand_loyalty": beh.get("brand_loyalty"),
                        "trust_level": beh.get("trust_level"),
                        "tech_savviness": beh.get("tech_savviness"),
                        "responsiveness": beh.get("responsiveness"),
                        "peak_contact_hours": as_list(beh.get("peak_contact_hours", []))
                    }

                    cfg_demographics = {
                        "household_size": dem.get("household_size"),
                        "marital_status": dem.get("marital_status"),
                        "children_count": dem.get("children_count"),
                        "home_owner": as_bool(dem.get("home_owner")),
                        "vehicle": as_bool(dem.get("vehicle")),
                        "commute_minutes": dem.get("commute_minutes")
                    }

                    cfg = {
                        "business_id": manager_business_id,
                        "meta": {
                            "agent_id": aid,
                            "created_at": int(time.time()),
                            "created_at_iso": now_iso,
                            "version": "",
                            "synthetic_flag": True
                        },
                        
                        "agent_name": name,
                        "agent_role": role,
                        "avatar": avatar,
                        "profile": profile,
                        "financial": cfg_financial,
                        "behavioral": cfg_behavioral,
                        "demographics": cfg_demographics,
                        "validation_issues": validation_issues,

                        "social_graph": "",
                        "normalized": True,
                    }

                    # Сохранение
                    await upsert_agent_config(aid, cfg)
                    saved = await get_agent_config(aid) or {}
                    created.append(saved)
                except Exception:
                    logging.exception("failed to upsert generated agent at index %s", idx)
                    continue

            try:
                await delete_agent_config(manager_agent_id)
            except Exception:
                logging.exception("failed to delete temporary manager config %s", manager_agent_id)

            return JSONResponse({"ok": True, "created": len(created), "agents": created})
        except Exception as e:
            logging.exception("autocreate_llm failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
