# src/modules/clients/community_agents/utils.py

import re
import logging

from src.modules.clients.community_agents.agent_store_db import get_agent_config
from src.modules.clients.community_agents.instructions import _normalize_persona_cfg, build_instruction, combine_instructions

async def build_system_instruction_for_customer(agent_id: str, override_type: str | None = None) -> tuple[str | None, dict | None]:
    """Возвращает (system_instruction, cfg).
    Использует поле cfg['instruction_type'] или cfg['persona'].get('default_type') для выбора типа.
    """
    try:
        cfg = await get_agent_config(str(agent_id))
    except Exception:
        logging.exception("Failed to load agent config for %s", agent_id)
        cfg = None

    # Нормализуем profile из cfg
    persona_meta = _normalize_persona_cfg(cfg if isinstance(cfg, dict) else {})
    
    try:
        system_instr = build_instruction(persona_meta, content_type=override_type)
    except Exception:
        logging.exception("Failed to build instruction for %s with type=%s", agent_id, override_type)
        system_instr = combine_instructions("")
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

    # эмодзи
    if '👍' in s: return 1
    if '👎' in s: return -1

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

