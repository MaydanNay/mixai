# src/modules/clients/community_agents/utils.py

import re
import json
import math
import logging
from typing import Any, Dict, List, Optional

from src.modules.clients.community_agents.instructions import build_instruction
from src.modules.clients.community_agents.agent_store_db import get_agent_config

async def build_system_instruction_for_customer(agent_id: str, override_type: str | None = None) -> tuple[str | None, dict | None]:
    """Возвращает (system_instruction, cfg).
    Использует поле cfg['instruction_type'] или cfg['persona'].get('default_type') для выбора типа.
    """
    try:
        cfg = await get_agent_config(str(agent_id))
    except Exception:
        logging.exception("Failed to load agent config for %s", agent_id)
        cfg = None

    try:
        system_instr = build_instruction(cfg, content_type=override_type)
        logging.info(f"system_instr: {system_instr}")
    except Exception:
        logging.exception("Failed to build instruction for %s with type=%s", agent_id, override_type)
    return system_instr, cfg


def extract_gender_simple(cfg) -> str | None:
    """Жёстко: ожидаем структуру как в примере.
    Возвращает "female" или "male" или None.
    """
    try:
        if not cfg:
            return None
        
        cfg_obj = cfg
        profile = cfg_obj.get("profile")
        if not profile or not isinstance(profile, dict):
            return None

        g = profile.get("gender")
        if not g:
            return None

        s = str(g).strip().lower()
        if s in ("female", "f", "woman", "girl", "женский", "жен"):
            return "female"
        if s in ("male", "m", "man", "boy", "мужской", "муж"):
            return "male"
        
        # попытка contains
        if "female" in s or "жен" in s:
            return "female"
        if "male" in s or "муж" in s:
            return "male"
    except Exception:
        return None

    return None


def parse_reaction_to_int(val) -> int | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        try:
            n = int(val)
            if n > 0: return 1
            if n < 0: return -1
            return 0
        except Exception:
            return None

    s = str(val).strip().lower()
    if not s:
        return None

    # явные whole-word проверки (рус/англ)
    if re.search(r'\b(like|liked|лайк|положительно|хорошо)\b', s, flags=re.IGNORECASE):
        return 1
    if re.search(r'\b(dislike|disliked|дизлайк|отрицательно)\b', s, flags=re.IGNORECASE):
        return -1
    if re.search(r'\b(neutral|none|нейтрально|ничего|н/д)\b', s, flags=re.IGNORECASE):
        return 0

    # числа отдельно
    m2 = re.search(r'([+-]?\d+)', s)
    if m2:
        try:
            n = int(m2.group(1))
            if n > 0: return 1
            if n < 0: return -1
            return 0
        except Exception:
            pass

    return None


def parse_json_safe(v: Any) -> Any:
    if v is None: 
        return None
    if isinstance(v, (dict, list)):
        return v
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return None
        try:
            return json.loads(s)
        except Exception:
            import re
            m = re.search(r'(\{[\s\S]*\}|\[[\s\S]*\])', s)
            if m:
                try:
                    return json.loads(m.group(1))
                except Exception:
                    return None
            return None
    return None

def normalize_list(v: Any) -> List[Any]:
    if v is None:
        return []
    if isinstance(v, list):
        return v
    if isinstance(v, str):
        if '\n' in v:
            items = [s.strip() for s in v.splitlines() if s.strip()]
            return items
        # split by comma but keep items that have commas inside (best-effort)
        parts = [s.strip() for s in v.split(',') if s.strip()]
        return parts
    return [v]

def to_bool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    s = str(v).strip().lower()
    return s in ("true", "1", "yes", "y", "да", "t")

def to_int_or_none(v: Any) -> Optional[int]:
    if v is None or v == "":
        return None
    if isinstance(v, int):
        return v
    try:
        return int(float(str(v).replace(',', '.')))
    except Exception:
        return None

def to_float_or_none(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(',', '.'))
    except Exception:
        return None



def extract_agent(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Извлекает широкий набор полей из конфигурации агента (cfg).
    Возвращает словарь с нормализованными значениями.
    """
    out: Dict[str, Any] = {}

    # Простые топовые поля (могут находиться как в корне, так и в cfg['meta'])
    out["agent_id"] = cfg.get("agent_id") or (cfg.get("meta") or {}).get("agent_id") or (cfg.get("meta") or {}).get("agent_id")
    out["business_id"] = cfg.get("business_id") or cfg.get("business") or (cfg.get("meta") or {}).get("business_id")
    out["agent_name"] = cfg.get("agent_name") or cfg.get("agent") and cfg["agent"].get("agent_name") or None
    out["agent_role"] = cfg.get("agent_role") or cfg.get("agent") and cfg["agent"].get("agent_role") or None
    out["avatar"] = cfg.get("avatar") or None
    out["normalized"] = to_bool(cfg.get("normalized") if "normalized" in cfg else (cfg.get("meta") or {}).get("normalized"))

    # meta timestamps
    meta = cfg.get("meta") or {}
    out["created_at"] = meta.get("created_at") or meta.get("created_at_iso") or None
    out["created_at_iso"] = meta.get("created_at_iso") or None
    out["synthetic_flag"] = to_bool(meta.get("synthetic_flag"))

    # profile может быть строкой (текст биографии) или объектом
    profile_field = cfg.get("profile")
    profile_obj = None
    profile_text = None

    if isinstance(profile_field, dict):
        profile_obj = profile_field
    elif isinstance(profile_field, str):
        # если строка — возможно plain-text biography или JSON
        parsed = parse_json_safe(profile_field)
        if isinstance(parsed, dict):
            profile_obj = parsed
        else:
            profile_text = profile_field.strip()
    else:
        # попробовать взять profile из вложенного agent
        nested = cfg.get("agent") or {}
        pf = nested.get("profile")
        if isinstance(pf, dict):
            profile_obj = pf
        elif isinstance(pf, str):
            parsed = parse_json_safe(pf)
            if isinstance(parsed, dict):
                profile_obj = parsed
            else:
                profile_text = pf.strip()

    # Если объект не найден, но есть общая строка 'profile' в cfg (иногда profile как текст в корне)
    if profile_obj is None and profile_text is None and isinstance(cfg.get("profile"), str):
        profile_text = cfg.get("profile").strip()

    out["profile_text"] = profile_text
    out["profile"] = profile_obj or {}

    # удобная ссылка на p = profile object (пустой dict если нет)
    p = out["profile"]

    # --- Демография ---
    dem = cfg.get("demographics") or p.get("demographics") or {}
    out["demographics"] = {
        "age": to_int_or_none(dem.get("age")),
        "birth": dem.get("birth") or None,
        "gender": dem.get("gender") or None,
        "country": dem.get("country") or None,
        "region": dem.get("region") or None,
        "city": dem.get("city") or None,
        "timezone": dem.get("timezone") or None,
        "marital_status": dem.get("marital_status") or None,
        "children_count": to_int_or_none(dem.get("children_count")),
        "education_level": dem.get("education_level") or None,
        "hobbies": normalize_list(dem.get("hobbies")),
        "home_owner": to_bool(dem.get("home_owner")),
        "vehicle": to_bool(dem.get("vehicle")),
        "family_tree": normalize_list(dem.get("family_tree")),
        "commute_minutes": to_int_or_none(dem.get("commute_minutes")),
    }

    # --- Психология / личность ---
    psy = cfg.get("psychology") or p.get("psychology") or {}
    personality = psy.get("personality") or {}
    big5 = personality.get("big5") or {}
    out["psychology"] = {
        "religion": psy.get("religion"),
        "worldview": psy.get("worldview"),
        "core_values": psy.get("core_values") or (personality.get("values") if isinstance(personality.get("values"), str) else None),
        "core_values_list": normalize_list(personality.get("values") or psy.get("core_values") or []),
        "moral_principles": psy.get("moral_principles"),
        "self_concept": psy.get("self_concept"),
        "fears": psy.get("fears"),
        "dream": psy.get("dream"),
        "motivations": psy.get("motivations"),
        "achievements": psy.get("achievements"),
        "character": psy.get("character"),
        "temperament": psy.get("temperament"),
        "personality_big5": {
            "openness": to_float_or_none(big5.get("openness")),
            "conscientiousness": to_float_or_none(big5.get("conscientiousness")),
            "extraversion": to_float_or_none(big5.get("extraversion")),
            "agreeableness": to_float_or_none(big5.get("agreeableness")),
            "neuroticism": to_float_or_none(big5.get("neuroticism")),
        },
        "personality_values": normalize_list(personality.get("values") or []),
        "personality_quirks": normalize_list(personality.get("quirks") or []),
        "advantages": psy.get("advantages"),
        "disadvantages": psy.get("disadvantages"),
    }

    # --- Physical health ---
    ph = cfg.get("physical_health") or p.get("physical_health") or {}
    height = to_float_or_none(ph.get("height_cm"))
    weight = to_float_or_none(ph.get("weight_kg"))
    bmi = None
    if height and weight:
        try:
            h_m = float(height) / 100.0
            if h_m > 0:
                bmi = round(float(weight) / (h_m * h_m), 2)
        except Exception:
            bmi = None

    out["physical_health"] = {
        "height_cm": height,
        "weight_kg": weight,
        "bmi": bmi,
        "hair_growth": ph.get("hair_growth") or {},
        "disabilities": normalize_list(ph.get("disabilities") or []),
        "allergies": normalize_list(ph.get("allergies") or []),
        "chronic_conditions": normalize_list(ph.get("chronic_conditions") or []),
        "healthy_habits": normalize_list(ph.get("healthy_habits") or []),
        "bad_habits": normalize_list(ph.get("bad_habits") or []),
    }

    # --- Финансы (внутри profile.financial или cfg['financial']) ---
    fin = cfg.get("financial") or p.get("financial") or {}
    # Если expenses_breakdown приходит как массив строк "food:100, rent:500" пытаемся превратить в dict
    eb = fin.get("expenses_breakdown")
    if isinstance(eb, str):
        bd = {}
        for part in [s.strip() for s in eb.split(',') if s.strip()]:
            if ':' in part:
                k, v = part.split(':', 1)
                bd[k.strip()] = to_float_or_none(v.strip())
            else:
                bd[part] = None
        eb = bd

    out["financial"] = {
        "currency": fin.get("currency") or None,
        "income_monthly": to_float_or_none(fin.get("income_monthly")),
        "income_type": fin.get("income_type"),
        "income_sources": normalize_list(fin.get("income_sources")),
        "expenses_monthly": to_float_or_none(fin.get("expenses_monthly")),
        "expenses_breakdown": eb or {},
        "disposable_income": to_float_or_none(fin.get("disposable_income")),
        "savings_rate": to_float_or_none(fin.get("savings_rate")),
        "debt_total": to_float_or_none(fin.get("debt_total")),
        "credit_score_sim": fin.get("credit_score_sim"),
        "budget_for_product": to_float_or_none(fin.get("budget_for_product")),
        "price_sensitivity": fin.get("price_sensitivity"),
        "financial_shock_resilience_months": to_float_or_none(fin.get("financial_shock_resilience_months")),
    }

    # behavioral (покупательское поведение)
    beh = cfg.get("behavioral") or p.get("behavioral") or {}
    out["behavioral"] = {
        "purchase_frequency": beh.get("purchase_frequency"),
        "avg_order_value": to_float_or_none(beh.get("avg_order_value")),
        "preferred_channels": normalize_list(beh.get("preferred_channels")),
        "decision_time_days": to_int_or_none(beh.get("decision_time_days")),
        "brand_loyalty": beh.get("brand_loyalty"),
        "trust_level": beh.get("trust_level"),
        "tech_savviness": beh.get("tech_savviness"),
        "responsiveness": beh.get("responsiveness"),
        "peak_contact_hours": normalize_list(beh.get("peak_contact_hours")),
    }

    # навыки / компетенции / текстовые поля
    out["expertise"] = normalize_list(p.get("expertise") or cfg.get("expertise") or [])
    out["hard_skills"] = normalize_list(p.get("hard_skills") or cfg.get("hard_skills") or [])
    out["soft_skills"] = normalize_list(p.get("soft_skills") or cfg.get("soft_skills") or [])
    out["languages"] = normalize_list(p.get("languages") or cfg.get("languages") or [])
    out["core_values_list"] = normalize_list(p.get("core_values") or out["psychology"].get("personality_values") or [])
    out["motivations"] = p.get("motivations") or None
    out["short_goals"] = p.get("short_goals") or None
    out["long_goals"] = p.get("long_goals") or None
    out["daily_routine"] = p.get("daily_routine") or None
    out["favorite_topics"] = normalize_list(p.get("favorite_topics") or cfg.get("favorite_topics") or [])
    out["disliked_topics"] = normalize_list(p.get("disliked_topics") or cfg.get("disliked_topics") or [])

    # social_graph и дополнительные поля
    out["social_graph"] = cfg.get("social_graph") or cfg.get("social") or None
    out["agent_tools"] = cfg.get("agent_tools") or None
    out["raw_config"] = cfg  # сохраняем оригинал если нужно

    return out
