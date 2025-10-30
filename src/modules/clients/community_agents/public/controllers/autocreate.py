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
from src.modules.clients.community_agents.schemas.capabilities import get_capabilities_schema
from src.modules.clients.community_agents.agent_store_db import get_agent_config, upsert_agent_config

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


async def call_responses_api(system_instruction, user_prompt, wrapper_schema):
    # response_format={
    #     "type": "json_schema",
    #     "json_schema": cap_schema,
    #     "strict": True
    # },

    try:
        resp = await openai_client.responses.create(
            model = "gpt-4o-mini",
            input = [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt}
            ],
            text = {
                "format": {
                    "type": "json_schema",
                    "name": "core",
                    "schema": wrapper_schema,
                    "strict": True
                }
            },
            temperature = 0.0,
            max_output_tokens = 12000
        )
        return resp
    except Exception as e:
        logging.exception("Responses API call failed")
        return JSONResponse({"ok": False, "error": f"responses api failed: {e}"}, status_code=500)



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
            manager_business_id = business_id_in or str(uuid.uuid4())

            # Получаем основную схему
            explanation_and_example, schema = await core_schema()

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

            # schema — то, что вы уже формируете и которое сейчас имеет type: "array"
            wrapper_schema = {
                "type": "object",
                "properties": {
                    "agents": {
                        "type": "array",
                        "minItems": count,
                        "maxItems": count,
                        "items": schema
                    }
                },
                "required": ["agents"],
                "additionalProperties": False,
            }

            # --- вставить сразу тут, прямо после определения wrapper_schema ---
            def forbid_additional(sch):
                if not isinstance(sch, dict):
                    return sch
                if sch.get("type") == "object" or "properties" in sch:
                    sch.setdefault("additionalProperties", False)
                props = sch.get("properties")
                if isinstance(props, dict):
                    for v in props.values():
                        forbid_additional(v)
                items = sch.get("items")
                if isinstance(items, dict):
                    forbid_additional(items)
                elif isinstance(items, list):
                    for it in items:
                        forbid_additional(it)
                for comb in ("oneOf", "anyOf", "allOf"):
                    if comb in sch and isinstance(sch[comb], list):
                        for sub in sch[comb]:
                            forbid_additional(sub)
                return sch

            forbid_additional(wrapper_schema)



            # ---------------- Call Responses API directly ----------------
            resp = call_responses_api(
                system_instruction = system_instruction,
                user_prompt = user_prompt,
                wrapper_schema = wrapper_schema
            )



            # ---------------- Parse the API result robustly ----------------
            parsed = None
            parsed = getattr(resp, "output_parsed", None)
            if parsed is not None and not isinstance(parsed, (dict, list)):
                try:
                    parsed = json.loads(json.dumps(parsed))
                except Exception:
                    parsed = None

            # If parsed is a dict and contains the named format (e.g. "core") or wrapper "agents", unwrap it
            if isinstance(parsed, dict):
                if "core" in parsed and isinstance(parsed["core"], (dict, list)):
                    parsed = parsed["core"]
                elif "agents" in parsed and isinstance(parsed["agents"], list):
                    parsed = parsed["agents"]
                else:
                    for v in parsed.values():
                        if isinstance(v, list):
                            parsed = v
                            break

            # If still None or not list, try to extract JSON text from resp.output (SDK objects) robustly
            if not isinstance(parsed, list):
                try:
                    outputs = getattr(resp, "output", None)
                    texts = []

                    # outputs may be a list of ResponseOutputMessage objects or dicts
                    if isinstance(outputs, list):
                        for frag in outputs:
                            content = getattr(frag, "content", None) if not isinstance(frag, dict) else frag.get("content")
                            if isinstance(content, list):
                                for c in content:
                                    text_piece = None
                                    if isinstance(c, dict):
                                        if c.get("type") == "output_text":
                                            text_piece = c.get("text")
                                    else:
                                        text_piece = getattr(c, "text", None)
                                    if text_piece:
                                        texts.append(text_piece)
                    out_text = "\n".join(texts).strip() if texts else None

                    # fallback: resp.output_text attribute (some SDK responses provide this)
                    if not out_text and hasattr(resp, "output_text"):
                        out_text = getattr(resp, "output_text", None)

                    # If we have some text, try to json.loads it (try object or array)
                    if out_text:
                        try:
                            parsed_candidate = json.loads(out_text)
                            parsed = parsed_candidate
                        except Exception:
                            m = re.search(r'(\{.*\}|\[.*\])', out_text, flags=re.S)
                            if m:
                                try:
                                    parsed = json.loads(m.group(1))
                                except Exception:
                                    parsed = None
                except Exception:
                    parsed = None

            # If parsed is a dict with agents key, unwrap to list
            if isinstance(parsed, dict) and "agents" in parsed and isinstance(parsed["agents"], list):
                parsed = parsed["agents"]

            # Final check: require list
            if not isinstance(parsed, list):
                logging.error("Responses API did not return a JSON array after robust parsing; resp=%r", resp)
                raw = getattr(resp, "raw", None) or str(resp)
                return JSONResponse({"ok": False, "error": "LLM returned non-list or unparsable JSON", "raw": raw}, status_code=500)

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


            # "metadata": {
            #     "type": "object",
            #     "required": ["schema_version", "generated_at"],
            #     "properties": {
            #         "schema_version": {"type": "string"},
            #         "generated_at": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"},
            #         "source": {"type": "string"},
            #         "seed": {"type": ["string","integer"]}
            #     }
            # }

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

                    dem = item.get("demographics") or {}
                    cfg_demographics = {
                        "gender": dem.get("gender"),
                        "birth": dem.get("birth"),
                        "age": dem.get("age"),
                        "country": dem.get("country"),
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
                    personality = psy.get("personality") or {}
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
                        "weight_kg": phy_h.get("weight_kg"),
                        "hair_growth": phy_h.get("hair_growth"),
                        "disabilities": phy_h.get("disabilities"),
                        "chronic_conditions": phy_h.get("chronic_conditions"),
                        "healthy_habits": phy_h.get("healthy_habits"),
                        "bad_habits": phy_h.get("bad_habits"),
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
                        "profile": profile,
                        "avatar": avatar,
                        "demographics": cfg_demographics,
                        "psychology": cfg_psychology,
                        "physical_health": cfg_physical_health,
                        "social_graph": "",
                        "normalized": True,
                    }


                    # --- Сгенерировать capabilities на основе одного core-профиля ---
                    try:
                        cap_sys, cap_schema = await get_capabilities_schema(1)

                        user_prompt_for_cap = (
                            "Input core_profile (JSON). Generate exactly 1 capabilities object "
                            "matching the provided JSON schema. Return ONLY the JSON array/object.\n\n"
                            f"core_profile: {json.dumps(item, ensure_ascii=False)}"
                        )

                        # ---------------- Call Responses API directly ----------------
                        cap_resp = call_responses_api(
                            system_instruction = cap_sys,
                            user_prompt = user_prompt_for_cap,
                            wrapper_schema = cap_schema
                        )

                        # парсинг аналогично core (robust)
                        cap_parsed = getattr(cap_resp, "output_parsed", None)
                        if cap_parsed is None:
                            # попробовать извлечь из output_text
                            try:
                                if hasattr(cap_resp, "output_text"):
                                    cap_parsed = json.loads(cap_resp.output_text)
                            except Exception:
                                m = re.search(r'(\{.*\}|\[.*\])', str(getattr(cap_resp, "output_text", "")), flags=re.S)
                                if m:
                                    try:
                                        cap_parsed = json.loads(m.group(1))
                                    except Exception:
                                        cap_parsed = None

                        # приведение к объекту (возвращаем один объект)
                        cap_obj = None
                        if isinstance(cap_parsed, list) and len(cap_parsed) > 0:
                            cap_obj = cap_parsed[0]
                        elif isinstance(cap_parsed, dict):
                            cap_obj = cap_parsed

                        if not isinstance(cap_obj, dict):
                            logging.warning("capabilities generation failed or returned invalid JSON for agent %s", aid)
                            cap_obj = {"note": "capabilities_generation_failed", "inference_notes": "see logs"}

                    except Exception:
                        logging.exception("failed to generate capabilities for agent %s", aid)
                        cap_obj = {"note": "capabilities_generation_error"}

                    # Добалвяем capabilities в cfg
                    cfg["capabilities"] = cap_obj

                    # Сохранение
                    await upsert_agent_config(aid, cfg)
                    saved = await get_agent_config(aid) or {}
                    created.append(saved)
                except Exception:
                    logging.exception("failed to upsert generated agent at index %s", idx)
                    continue
            return JSONResponse({"ok": True, "created": len(created), "agents": created})
        except Exception as e:
            logging.exception("autocreate_llm failed")
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)
