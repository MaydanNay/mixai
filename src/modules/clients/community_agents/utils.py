# src/modules/clients/community_agents/utils.py

import re
import json
import logging
import html as _html
from typing import Any, Dict, List, Optional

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

    s = str(val).strip()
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
        parts = [s.strip() for s in v.split(',') if s.strip()]
        return parts
    return [v]

def normalize_any_list(v):
    parsed = parse_json_safe(v)
    if parsed is not None:
        return normalize_list(parsed)
    return normalize_list(v)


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



def extract_agents_from_response(resp: Any) -> Optional[List[Dict]]:
    """Попытаться извлечь список агентов из ответа SDK.
    Возвращает list[dict] или None (если не получилось).
    """
    parsed = getattr(resp, "output_parsed", None)
    if parsed is not None:
        return _unwrap_agents(parsed)

    # 2) поле output_text (SDK/old responses)
    out_text = getattr(resp, "output_text", None)
    if out_text:
        parsed = _try_load_json(out_text)
        if parsed is not None:
            return _unwrap_agents(parsed)

    # 3) иногда SDK возвращает output = [ { "content": [ { "type":"output_text", "text": "..." } ] } ]
    outputs = getattr(resp, "output", None)
    if isinstance(outputs, list):
        texts = []
        for frag in outputs:
            # frag может быть dict или объект — пробуем оба
            content = frag.get("content") if isinstance(frag, dict) else getattr(frag, "content", None)
            if not content:
                continue
            for c in content:
                text_piece = c.get("text") if isinstance(c, dict) else getattr(c, "text", None)
                if text_piece:
                    texts.append(text_piece)
        if texts:
            out_text = "\n".join(texts)
            parsed = _try_load_json(out_text)
            if parsed is not None:
                return _unwrap_agents(parsed)

    # 4) regex fallback: найти первый JSON-объект/массив в тексте
    combined = getattr(resp, "output_text", "") or str(resp)
    m = re.search(r'(\{[\s\S]*?\}|\[[\s\S]*?\])', combined, flags=re.S)
    if m:
        try:
            parsed = json.loads(m.group(1))
            return _unwrap_agents(parsed)
        except Exception:
            logging.debug("regex json load failed", exc_info=True)

    return None

def _try_load_json(text: str):
    try:
        return json.loads(text)
    except Exception:
        return None

def _unwrap_agents(parsed: Any) -> Optional[List[Dict]]:
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        if "agents" in parsed and isinstance(parsed["agents"], list):
            return parsed["agents"]
        for v in parsed.values():
            if isinstance(v, list):
                return v
    return None






# словарь русских меток для известных полей
LABELS_RU = {
    "demographics": "Демография",
    "age": "Возраст",
    "birth": "Дата рождения",
    "gender": "Пол",
    "country": "Страна",
    "region": "Регион",
    "city": "Город",
    "timezone": "Часовой пояс",
    "marital_status": "Семейное положение",
    "children_count": "Количество детей",
    "education_level": "Уровень образования",
    "hobbies": "Хобби",
    "home_owner": "Владеет жильём",
    "vehicle": "Автомобиль",
    "family_tree": "Состав семьи",

    "psychology": "Психология",
    "core_values": "Ценности",
    "motivations": "Мотивации",
    "fears": "Страхи",
    "personality": "Личность",
    "personality_big5": "Big5 (черты)",

    "physical_health": "Физическое здоровье",
    "height_cm": "Рост (см)",
    "weight_kg": "Вес (кг)",
    "bmi": "ИМТ",
    "allergies": "Аллергии",
    "chronic_conditions": "Хронические заболевания",

    "experience": "Опыт",
    "expertise": "Области экспертизы",
    "skills": "Навыки",
    "hard_skills": "Hard-скиллы",
    "soft_skills": "Soft-скиллы",
    "languages": "Языки",
    "current_occupation": "Текущая профессия",
    "occupation_history": "История занятости",

    "financial": "Финансы",
    "income_monthly": "Ежемесячный доход",
    "currency": "Валюта",
    "income_type": "Тип дохода",
    "income_sources": "Источники дохода",
    "expenses_monthly": "Ежемесячные расходы",
    "expenses_breakdown": "Распределение расходов",
    "savings_rate": "Доля сбережений",
    "debt_total": "Общий долг",
    "budget_for_product": "Бюджет на продукт",
    "price_sensitivity": "Чувствительность к цене",

    "behavioral": "Поведение покупателя",
    "purchase_frequency": "Частота покупок",
    "avg_order_value": "Средний чек",
    
    "preferred_channels": "Предпочитаемые каналы",
    "decision_time_days": "Время принятия решения (дней)",
    "brand_loyalty": "Лояльность бренду",
    "trust_level": "Уровень доверия",
    "tech_savviness": "Техническая грамотность",

    "favorite_topics": "Любимые темы",
    "disliked_topics": "Нелюбимые темы",
}

def _prettify_key(k: str) -> str:
    """Fallback: преобразовать snake_case в нормальную метку."""
    if not isinstance(k, str) or not k:
        return str(k)
    s = k.replace('_', ' ').strip()
    return s.capitalize()

# --- inline render helpers (заменяют _render_value / render_profile_html поведение) ---
def _render_primitive_inline(val) -> str:
    """Преобразует примитив / список / dict в одну строку, безопасно."""
    if val is None:
        return "<i>—</i>"
    if isinstance(val, bool):
        return "Да" if val else "Нет"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, str):
        s = val.strip()
        return _html.escape(s) if s else "<i>—</i>"
    if isinstance(val, list):
        if not val:
            return "<i>пусто</i>"
        # элементы примитивы или dict/list — привести в строку
        parts = []
        for it in val:
            if isinstance(it, (dict, list)):
                try:
                    parts.append(_html.escape(json.dumps(it, ensure_ascii=False)))
                except Exception:
                    parts.append(_html.escape(str(it)))
            else:
                parts.append(_html.escape(str(it)))
        return ", ".join(parts)
    if isinstance(val, dict):
        # представить как "k1: v1; k2: v2" (коротко)
        parts = []
        for kk, vv in val.items():
            kk_label = LABELS_RU.get(kk) or _prettify_key(kk)
            parts.append(f"{_html.escape(str(kk_label))}: {_html.escape(str(vv)) if not isinstance(vv, (dict, list)) else _html.escape(json.dumps(vv, ensure_ascii=False))}")
        return "; ".join(parts)
    try:
        return _html.escape(str(val))
    except Exception:
        return "<i>—</i>"

def _kv_line(label: str, value_html: str, level: int = 0) -> str:
    """Возвращает одну горизонтальную строку: <strong>Label:</strong> value"""
    pad = level * 12
    return f'<div style="padding-left:{pad}px;margin:4px 0;"><strong>{_html.escape(str(label))}:</strong>&nbsp;<span>{value_html}</span></div>'

def render_profile_html(agent_data: Any) -> str:
    """
    Новый компактный рендер. Ожидает нормализованный dict (output get_all_agent_data).
    Для каждого раздела (demographics, psychology, ...) выводит набор строк:
      <Label>: <Value>
    Если передан обычный profile (ненормализованный) — пытается обработать его максимально просто.
    """
    if not agent_data:
        return '<div><i>профиль пуст</i></div>'

    # если передали полную config (не нормализованные поля) — попробовать нормализовать
    likely_normalized = any(k in agent_data for k in ("demographics", "psychology", "financial", "behavioral", "experience"))
    data = agent_data
    if not likely_normalized:
        # попробовать извлечь profile/agent_data
        if isinstance(agent_data, dict) and any(k in agent_data for k in ("agent_data", "profile")):
            data = agent_data.get("agent_data") or agent_data.get("profile") or agent_data
        # иначе остаёмся с тем, что есть

    # корневой контейнер
    out = ['<div class="profile-compact">']

    # порядок секций — сначала известные
    sections_order = [
        "demographics", "psychology", "physical_health", "experience", "financial", "behavioral",
        "sociology", "memory", "private", "favorite_topics", "disliked_topics"
    ]

    for sec in sections_order:
        if sec not in data:
            continue
        sec_label = LABELS_RU.get(sec) or _prettify_key(sec)
        out.append(f'<div style="margin-top:10px;"><strong>{_html.escape(sec_label)}</strong></div>')
        sec_val = data.get(sec)
        # если секция — словарь с полями: выводим построчно каждое поле
        if isinstance(sec_val, dict):
            for k, v in sec_val.items():
                # красивое имя поля
                k_label = LABELS_RU.get(k) or _prettify_key(k)
                val_html = _render_primitive_inline(v)
                out.append(_kv_line(k_label, val_html, level=1))
        else:
            # если секция примитив / список — вывести одну строку
            val_html = _render_primitive_inline(sec_val)
            out.append(_kv_line("", val_html, level=1))

    # если в данных есть дополнительные ключи — вывести их в конце
    for k, v in data.items():
        if k in sections_order:
            continue
        k_label = LABELS_RU.get(k) or _prettify_key(k)
        # если value dict -> распаковать как набор строк
        if isinstance(v, dict):
            out.append(f'<div style="margin-top:8px;"><strong>{_html.escape(k_label)}</strong></div>')
            for kk, vv in v.items():
                kk_label = LABELS_RU.get(kk) or _prettify_key(kk)
                out.append(_kv_line(kk_label, _render_primitive_inline(vv), level=1))
        else:
            out.append(_kv_line(k_label, _render_primitive_inline(v), level=0))

    out.append('</div>')
    return ''.join(out)




def _extract_normalized_section(norm_section, key_name: str) -> dict:
    """norm_section = _normalize_section(...)
    Попытается вернуть dict блока в форме:
      - norm_section[key_name] (если есть)
      - иначе norm_section (если это dict)
      - иначе первый элемент списка, или {}
    """
    if isinstance(norm_section, dict):
        v = norm_section.get(key_name)
        if v is None:
            v = norm_section
    else:
        v = norm_section

    if v is None:
        return {}
    if isinstance(v, list):
        return v[0] if v and isinstance(v[0], dict) else {}
    if isinstance(v, dict):
        return v
    return {}