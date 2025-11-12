# src/modules/clients/community_agents/public/controllers/autocreate.py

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

from src.modules.clients.community_agents.schemas.core import get_core_schema
from src.modules.clients.community_agents.schemas.financial import get_fin_schema
from src.modules.clients.community_agents.schemas.memory import get_memory_schema
from src.modules.clients.community_agents.schemas.private import get_private_schema
from src.modules.clients.community_agents.schemas.experience import get_experienc_schema
from src.modules.clients.community_agents.schemas.behavioral import get_behavioral_schema
from src.modules.clients.community_agents.schemas.sociology import get_sociology_schema

from src.modules.clients.community_agents.utils import extract_agents_from_response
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

def _normalize_response_for_field(resp_obj, field_name):
    """Нормализует варианты ответов LLM для поля (experience/behavioral/...).
    Принимает:
      - resp_obj: результат extract_agents_from_response(...)
      - field_name: строка, например "experience"
    Возвращает: (wrapper_dict, field_value)
      - wrapper_dict: dict (если возможно) с ключом field_name, либо {'note': '..._generation_error'}
      - field_value: значение внутри wrapper_dict[field_name] или None
    """
    if isinstance(resp_obj, dict) and field_name in resp_obj:
        return resp_obj, resp_obj.get(field_name)
    if isinstance(resp_obj, list):
        if len(resp_obj) == 1 and isinstance(resp_obj[0], dict) and field_name in resp_obj[0]:
            return resp_obj[0], resp_obj[0].get(field_name)
        return {field_name: resp_obj}, resp_obj
    if isinstance(resp_obj, str):
        try:
            parsed = json.loads(resp_obj)
            return _normalize_response_for_field(parsed, field_name)
        except Exception:
            pass
    return {"note": f"{field_name}_generation_error", "raw": resp_obj}, None


async def call_responses_api(system_instruction, user_prompt, wrapper_schema, wrapper_name="core"):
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
                    "name": wrapper_name,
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
        return {"ok": False, "error": f"responses api failed: {e}"}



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
            now_iso = now.isoformat()  
            criteria = payload.get("criteria") or {}

            # Получаем основную схему
            system_instruction, example_agent, schema = await get_core_schema(count)

            # Собираем user prompt, включаем критерии в виде простого списка
            criteria_lines = []
            if isinstance(criteria, dict):
                for k, v in criteria.items():
                    if v is None or v == "":
                        continue
                    criteria_lines.append(f"{k}: {v}")
            criteria_text = "\n".join(criteria_lines) if criteria_lines else "no extra constraints"

            # Сформируем пользовательский запрос
            user_prompt = (
                f"Сгенерируй {count} уникальных агентов.\n"
                f"Запрос отправлен: {now_iso}\n"
                f"Учитывай критерии:\n{criteria_text}\n"
                "Каждому агенту дай уникальное человеческое имя и заполни все поля уникальными значениями.\n\n"
                "Полный пример одного валидного агента (используй как образец структуры и типов):\n"
                + json.dumps(example_agent, ensure_ascii=False, indent=2)
            )

            # Вызываем Responses API
            resp = await call_responses_api(
                system_instruction = system_instruction,
                user_prompt = user_prompt,
                wrapper_schema = schema,
                wrapper_name = "core"
            )

            # Парсинг ответа OpenAI
            agents = extract_agents_from_response(resp)
            if not isinstance(agents, list):
                logging.error("Failed to parse agents from response; resp=%r", getattr(resp, "output_text", repr(resp)))
                return JSONResponse({"ok": False, "error": "LLM returned non-list or unparsable JSON", "raw": str(resp)}, status_code=500)



            # ----- CORE -----
            created = []
            for idx, agent in enumerate(agents):
                try:
                    if not isinstance(agent, dict):
                        continue

                    # Нормализуем поля
                    aid = str(uuid.uuid4())
                    demographics = agent.get("demographics") or {}
                    gender = demographics.get("gender") or None
                    if gender == "Мужской":
                        agent_avatar = "/store/images/default_male_avatar.svg"
                    elif gender == "Женский":
                        agent_avatar = "/store/images/default_female_avatar.svg"
                    else:
                        agent_avatar = "/store/images/default_avatar.svg"

                    logging.info(f"gender: {gender}")
                    logging.info(f"agent_avatar: {agent_avatar}")
                    psychology = agent.get("psychology") or {}
                    physical_health = agent.get("physical_health") or {}
                
                    cfg = {
                        "meta": {
                            "agent_id": aid,
                            "created_at": int(time.time()),
                            "created_at_iso": now_iso,
                            "version": "",
                            "synthetic_flag": True
                        },
                        "agent_name": agent.get("agent_name"),
                        "agent_role": agent.get("agent_role"),
                        "agent_profile": agent.get("agent_profile"),
                        "agent_avatar": agent_avatar,
                        "agent_data": {
                            "demographics": demographics,
                            "psychology": psychology,
                            "physical_health": physical_health,
                        }
                    }



                    # ----- EXPERIENCE -----
                    try:
                        exp_sys, exp_example, exp_schema = await get_experienc_schema(1, agent)

                        user_prompt_for_cap = (
                            "Input core_profile (JSON). Generate exactly 1 experiences object "
                            "matching the provided JSON schema. Return ONLY the JSON array/object.\n\n"
                            "Полный пример одного валидного агента (используй как образец структуры и типов):\n"
                            + json.dumps(exp_example, ensure_ascii=False, indent=2)
                        )

                        # Вызываем Responses API
                        exp_resp = await call_responses_api(
                            system_instruction = exp_sys,
                            user_prompt = user_prompt_for_cap,
                            wrapper_schema = exp_schema,
                            wrapper_name = "experience"
                        )

                        # Парсинг ответа OpenAI
                        raw_exp = extract_agents_from_response(exp_resp)
                        exp_obj, exp_data = _normalize_response_for_field(raw_exp, "experience")
                        if exp_data is None:
                            logging.error("Failed to parse experience from response; resp=%r", getattr(exp_resp, "output_text", repr(exp_resp)))
                            raise ValueError("experience parsing failed")
                        
                        exp_data = exp_obj.get("experience")
                    except Exception:
                        logging.exception("failed to generate experience for agent %s", aid)
                        exp_obj = {"note": "experience_generation_error"}
                        exp_data = None

                    # Добалвяем experience в cfg
                    agent_data = cfg.get("agent_data")
                    agent_data["experience"] = exp_obj



                    # ----- BEHAVIORAL -----
                    try:
                    #     profile_with_exp = dict(agent)
                    #     profile_with_exp["experience"] = exp_data
                    #     beh_sys, beh_example, beh_schema = await get_behavioral_schema(1, profile_with_exp)

                        beh_sys, beh_example, beh_schema = await get_behavioral_schema(1, agent_data)

                        user_prompt_for_beh = (
                            "Input profile (core + experience). Generate exactly 1 behavioral object "
                            "matching the provided JSON schema. Return ONLY the JSON object/array.\n\n"
                            "Полный пример одного валидного объекта (используй как образец структуры и типов):\n"
                            + json.dumps(beh_example, ensure_ascii=False, indent=2)
                        )

                        # Вызываем Responses API
                        beh_resp = await call_responses_api(
                            system_instruction = beh_sys,
                            user_prompt = user_prompt_for_beh,
                            wrapper_schema = beh_schema,
                            wrapper_name = "behavioral"
                        )

                        raw_beh = extract_agents_from_response(beh_resp)
                        beh_obj, beh_data = _normalize_response_for_field(raw_beh, "behavioral")
                        if beh_data is None:
                            logging.error("Failed to parse experience from response; resp=%r", getattr(beh_resp, "output_text", repr(beh_resp)))
                            raise ValueError("experience parsing failed")

                        beh_data = beh_obj.get("behavioral")
                    except Exception:
                        logging.exception("failed to generate behavioral for agent %s", aid)
                        beh_obj = {"note": "behavioral_generation_error"}
                        beh_data = None

                    agent_data["behavioral"] = beh_obj



                    # ----- SOCIOLOGY -----
                    try:
                        # profile_with_beh = dict(agent)
                        # profile_with_beh["experience"] = exp_data
                        # profile_with_beh["behavioral"] = beh_data
                        # soc_sys, soc_example, soc_schema = await get_sociology_schema(1, profile_with_beh)

                        soc_sys, soc_example, soc_schema = await get_sociology_schema(1, agent_data)

                        user_prompt_for_soc = (
                            "Input profile (core + experience + behavioral). Generate exactly 1 sociology object "
                            "matching the provided JSON schema. Return ONLY the JSON object/array.\n\n"
                            "Полный пример одного валидного объекта (используй как образец структуры и типов):\n"
                            + json.dumps(soc_example, ensure_ascii=False, indent=2)
                        )

                        # Вызываем Responses API
                        soc_resp = await call_responses_api(
                            system_instruction = soc_sys,
                            user_prompt = user_prompt_for_soc,
                            wrapper_schema = soc_schema,
                            wrapper_name = "sociology"
                        )

                        raw_soc = extract_agents_from_response(soc_resp)
                        soc_obj, soc_data = _normalize_response_for_field(raw_soc, "sociology")
                        if soc_data is None:
                            logging.error("Failed to parse experience from response; resp=%r", getattr(soc_resp, "output_text", repr(soc_resp)))
                            raise ValueError("experience parsing failed")
                        
                        soc_data = soc_obj.get("sociology")
                    except Exception:
                        logging.exception("failed to generate sociology for agent %s", aid)
                        soc_obj = {"note": "sociology_generation_error"}
                        soc_data = None

                    agent_data["sociology"] = soc_obj



                    # ----- FINANCIAL -----
                    try:
                        profile_with_all = dict(agent)
                        profile_with_all["experience"] = exp_data
                        profile_with_all["behavioral"] = beh_data
                        profile_with_all["sociology"] = soc_data

                        fin_sys, fin_example, fin_schema = await get_fin_schema(1, profile_with_all)

                        user_prompt_for_fin = (
                            "Input profile (core + experience + behavioral + sociology). Generate exactly 1 financial object "
                            "matching the provided JSON schema. Return ONLY the JSON object/array.\n\n"
                            "Пример:\n" + json.dumps(fin_example, ensure_ascii=False, indent=2)
                        )

                        # Вызываем Responses API
                        fin_resp = await call_responses_api(
                            system_instruction=fin_sys,
                            user_prompt=user_prompt_for_fin,
                            wrapper_schema=fin_schema,
                            wrapper_name="financial"
                        )

                        raw_fin = extract_agents_from_response(fin_resp)
                        fin_obj, fin_data = _normalize_response_for_field(raw_fin, "financial")
                        if fin_data is None:
                            logging.error("Failed to parse experience from response; resp=%r", getattr(fin_resp, "output_text", repr(fin_resp)))
                            raise ValueError("experience parsing failed")

                        fin_data = fin_obj.get("financial")
                    except Exception:
                        logging.exception("failed to generate financial for agent %s", aid)
                        fin_obj = {"note": "financial_generation_error"}
                        fin_data = None

                    agent_data["financial"] = fin_obj



                    # ----- MEMORY -----
                    try:
                        profile_with_fin = dict(agent)
                        profile_with_fin["experience"] = exp_data
                        profile_with_fin["behavioral"] = beh_data
                        profile_with_fin["sociology"] = soc_data
                        profile_with_fin["financial"] = fin_data

                        mem_sys, mem_example, mem_schema = await get_memory_schema(1, profile_with_fin)

                        user_prompt_for_mem = (
                            "Input profile (core + experience + behavioral + sociology + financial). Generate exactly 1 memory object "
                            "matching the provided JSON schema. Return ONLY the JSON object/array.\n\n"
                            "Пример:\n" + json.dumps(mem_example, ensure_ascii=False, indent=2)
                        )

                        # Вызываем Responses API
                        mem_resp = await call_responses_api(
                            system_instruction=mem_sys,
                            user_prompt=user_prompt_for_mem,
                            wrapper_schema=mem_schema,
                            wrapper_name="memory"
                        )

                        raw_mem = extract_agents_from_response(mem_resp)
                        mem_obj, mem_data = _normalize_response_for_field(raw_mem, "memory")
                        if mem_data is None:
                            logging.error("Failed to parse experience from response; resp=%r", getattr(mem_resp, "output_text", repr(mem_resp)))
                            raise ValueError("experience parsing failed")
                        
                        mem_data = mem_obj.get("memory")
                    except Exception:
                        logging.exception("failed to generate memory for agent %s", aid)
                        mem_obj = {"note": "memory_generation_error"}
                        mem_data = None

                    agent_data["memory"] = mem_obj



                    # ----- PRIVATE -----
                    try:
                        profile_with_mem = dict(agent)
                        profile_with_mem["experience"] = exp_data
                        profile_with_mem["behavioral"] = beh_data
                        profile_with_mem["sociology"] = soc_data
                        profile_with_mem["financial"] = fin_data
                        profile_with_mem["memory"] = mem_data

                        priv_sys, priv_example, priv_schema = await get_private_schema(1, profile_with_mem)

                        user_prompt_for_priv = (
                            "Input profile (core + experience + behavioral + sociology + financial + memory). Generate exactly 1 private object "
                            "matching the provided JSON schema. Return ONLY the JSON object/array.\n\n"
                            "Пример:\n" + json.dumps(priv_example, ensure_ascii=False, indent=2)
                        )

                        # Вызываем Responses API
                        priv_resp = await call_responses_api(
                            system_instruction=priv_sys,
                            user_prompt=user_prompt_for_priv,
                            wrapper_schema=priv_schema,
                            wrapper_name="private"
                        )

                        raw_priv = extract_agents_from_response(priv_resp)
                        priv_obj, priv_data = _normalize_response_for_field(raw_priv, "private")
                        if priv_data is None:
                            logging.error("Failed to parse experience from response; resp=%r", getattr(priv_resp, "output_text", repr(priv_resp)))
                            raise ValueError("experience parsing failed")
                        
                        priv_data = priv_obj.get("private")
                    except Exception:
                        logging.exception("failed to generate private for agent %s", aid)
                        priv_obj = {"note": "private_generation_error"}
                        priv_data = None

                    agent_data["private"] = priv_obj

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
