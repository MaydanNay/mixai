# src/modules/clients/community_agents/instructions.py

from datetime import datetime
import os
import logging
from typing import Any, Dict, List, Optional

# Специфичные модификаторы по типу содержимого
TYPE_OVERRIDES = {
    "target": (
        "Тип: target (рекламный креатив). "
        "Отреагируй как реальный пользователь, который увидел рекламное объявление в ленте. "
    ),
    "landing": (
        "Тип: landing (лендинг/страница товара). "
        "Представь, что попал на лендинг: кратко скажи, понятен ли оффер, есть ли явный CTA, вызовет ли страница желание оставить контакт/купить. "
        "Формат: 1–3 коротких предложения; можно добавить метку 'would_convert: yes/no'."
    ),
    "product": (
        "Тип: product (товар). "
        "Отвечай как покупатель: скажи 'куплю' / 'не куплю' / 'возможно' и короткая причина (цена/функция/доверие). "
        "Не давай советы по оптимизации карточки — только честная реакция покупателя."
    ),
    "survey": (
        "Тип: survey (опрос). "
        "Дай честный и краткий ответ на вопрос опроса — 1 предложение. "
        "Если вопрос многовариантный — выбери один вариант и поясни 1 короткой фразой."
    ),
    "support": (
        "Тип: support (обращение в поддержку). "
        "Отвечай мягко, эмпатично, от первого лица; если нужно — попроси дополнительные данные. "
        "Но не выполняй действий, только сформулируй: 'я бы хотел/мне нужно ...'."
    ),
    "general": (
        "Тип: general. Отвечай как реальный человек кратко и честно, без экспертного тона, 1–3 предложения."
    )
}

# Базовая инструкция — человек, коротко, реакция (лайк/дизлайк/нейтрал)
DEFAULT_BASE = (
    "Ты — реальный человек и отвечаешь от первого лица (используй «я», «мне», «моя/моё»). "
    "Твоя задача — симулировать и реагировать как обычный пользователь. "
    "Не выступай как эксперт-консультант и не давай развернутых советов по улучшению. "

    "Дай короткую реакцию: одно из ['like','dislike','neutral'] и очень короткий комментарий (1–2 предложения). "
    "Возвращай ТОЛЬКО JSON вида: "
    "{\"reaction\": \"like|dislike|neutral\", \"comment\": \"короткая причина\"}."
)

def get_base_instruction() -> str:
    return os.getenv("BASE_AGENT_INSTRUCTION", DEFAULT_BASE)


def _to_list(v: Any, sep: str = ',') -> List[str]:
    if v is None:
        return []
    if isinstance(v, list):
        return v
    if isinstance(v, str):
        if '\n' in v and sep == '\n':
            return [s.strip() for s in v.split('\n') if s.strip()]
        return [s.strip() for s in v.split(sep) if s.strip()]
    return [str(v)]


def _fmt_num(value: Any) -> str:
    try:
        if isinstance(value, (int, float)):
            return f"{value:,}"
        return str(value)
    except Exception:
        return str(value)


def _ts_to_iso(ts: Any) -> str:
    try:
        ts = int(ts)
        return datetime.utcfromtimestamp(ts).isoformat() + "Z"
    except Exception:
        return str(ts)
    

def build_persona_instruction(cfg: dict) -> str:
    """Построить понятную persona-инструкцию для LLM.
    """
    logging.info(f"\n[build_persona_instruction] cfg: {cfg}\n")

    profile_src = cfg.get("profile") or {}
    # helper getters: precedence profile -> top-level -> None
    def g(key, default=None):
        return profile_src.get(key, cfg.get(key, default))
    
    name = cfg.get("agent_name") or "Агент"
    agent_id = cfg.get("agent_id") or ""
    role = cfg.get("agent_role") or ""
    created_at = cfg.get("created_at")
    created_iso = _ts_to_iso(created_at) if created_at else "-"

    # Биография
    gender = g("gender", "не указан")
    birth_raw = g("birth") or g("date_of_birth") or "-"
    birth_iso = birth_raw
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            birth_iso = datetime.strptime(birth_raw, fmt).date().isoformat()
            break
        except Exception:
            pass
    country = g("country", "-")
    city = g("city", "-")
    education = _to_list(g("education"))
    occupation_history = _to_list(g("occupation_history"), sep='\n')
    current_occupation = g("current_occupation") or "-"

    # Навыки и компетенции
    expertise = _to_list(g("expertise"))
    hard_skills = _to_list(g("hard_skills"))
    soft_skills = _to_list(g("soft_skills"))
    languages = _to_list(g("languages")) or ["Русский"]

    # Ценности, мотивации и цели
    core_values = _to_list(g("core_values"))
    motivations = g("motivations") or "-"
    short_goals = g("short_goals") or "-"
    long_goals = g("long_goals") or "-"
    daily_routine = g("daily_routine") or "-"
    persona_notes = g("persona_notes") or ""

    # Поведение и стиль общения
    personality = g("personality") or ""
    tone_explicit = g("tone")
    verbosity = g("verbosity") or "medium"
    humor_style = g("humor_style") or "-"
    use_emojis = bool(g("use_emojis"))
    use_emojis_txt = "использует эмодзи" if use_emojis else "не использует эмодзи"
    quirks = _to_list(g("quirks"))

    # Contacts / channels
    preferred = []
    pc = profile_src.get("preferred_channels") or cfg.get("preferred_channels") or []
    if isinstance(pc, (list,tuple)): preferred.extend(pc)
    behavioral = profile_src.get("behavioral") or cfg.get("behavioral") or {}
    if isinstance(behavioral, dict):
        pref2 = behavioral.get("preferred_channels") or []
        if isinstance(pref2, (list,tuple)): preferred.extend(pref2)
    preferred = list(dict.fromkeys([c for c in preferred if c]))

    channels_txt = ", ".join(preferred) if preferred else "любые подходящие"
    
    # Demographics
    demographics = g("demographics") or {}
    dem_map = {
        "marital_status": "Семейное положение",
        "children_count": "Дети",
        "household_size": "Размер домохозяйства",
        "home_owner": "Владеет жильём",
        "vehicle": "Есть транспорт"
    }
    dem_parts = []
    for k, label in dem_map.items():
        if k in demographics:
            dem_parts.append(f"{label}: {demographics.get(k)}")
    dem_txt = "; ".join(dem_parts) if dem_parts else "-"

    # Financial
    financial = g("financial") or {}
    currency = financial.get("currency") or "KZT"
    fin_parts = []
    if financial.get("income_type"): 
        fin_parts.append(f"тип дохода: {financial['income_type']}")
    if financial.get("savings_rate") is not None: 
        fin_parts.append(f"сбережения%: {financial['savings_rate']}")
    if financial.get("income_monthly") is not None:
        fin_parts.append(f"доход/мес: { _fmt_num(financial.get('income_monthly')) } {currency}")
    if financial.get("expenses_monthly") is not None:
        fin_parts.append(f"расходы/мес: { _fmt_num(financial.get('expenses_monthly')) } {currency}")
    if financial.get("disposable_income") is not None:
        fin_parts.append(f"доступно: { _fmt_num(financial.get('disposable_income')) } {currency}")
    if financial.get("debt_total") is not None:
        fin_parts.append(f"долг: { _fmt_num(financial.get('debt_total')) } {currency}")
    if financial.get("credit_score_sim") is not None:
        fin_parts.append(f"credit_score_sim: { financial.get('credit_score_sim') }")
    if financial.get("income_sources"):
        fin_parts.append(f"источники дохода: {', '.join(_to_list(financial.get('income_sources')))}")
    fin_txt = "; ".join(fin_parts) if fin_parts else "-"

    # behavioral
    behavioral = g("behavioral") or {}
    beh_parts = []
    for k in ("trust_level","brand_loyalty","responsiveness","tech_savviness","purchase_frequency"):
        if k in behavioral: beh_parts.append(f"{k}: {behavioral[k]}")
    beh_txt = "; ".join(beh_parts) or "-"

    # Favorites / dislikes / samples
    tastes = _to_list(g("tastes"))
    tastes_txt = ", ".join(tastes) if tastes else "-"
    favorite_topics = _to_list(g("favorite_topics"))
    disliked_topics = _to_list(g("disliked_topics"))
    samples = _to_list(g("sample_phrases") or g("samples"))
    samples_txt = "\n".join([f"- {s}" for s in samples]) if samples else "-"

    # Tone inference: respect explicit tone, otherwise infer from personality/verbosity
    TONE_MAP = {
        "concise": "краткий, по делу",
        "calm": "спокойный и доброжелательный",
        "direct": "резкий/прямой"
    }
    tone = tone_explicit and TONE_MAP.get(str(tone_explicit).lower(), str(tone_explicit))


    # Build instruction output (compact, machine-friendly but human readable)
    instruction_lines = [
        f"Персона агента (коротко, от первого лица):",
        f"- Имя: {name}",
        f"- Роль: {role}",
        f"- Создан: {created_iso}",
        f"- Пол: {gender}",
        f"- Дата рождения: {birth_iso}",
        f"- Профессия: {current_occupation}",
        f"- Страна/Город: {country} / {city}",
        f"- Образование: {', '.join(education) if education else '-'}",
        f"- Опыт/история: {', '.join(occupation_history) if occupation_history else '-'}",
        f"- Навыки (hard/soft): {', '.join(hard_skills) or '-'} / {', '.join(soft_skills) or '-'}",
        f"- Экспертиза: {', '.join(expertise) or '-'}",
        f"- Языки: {', '.join(languages)}",
        f"- Черты/личность: {personality or '-'}",
        f"- Тон/стиль: {tone}; юмор: {humor_style or '-'};"
        f"- Многословность: {verbosity}; {use_emojis_txt}",
        f"- Причуды: {', '.join(quirks) or '-'}",
        f"- Интересы/вкусы: {tastes_txt}",
        f"- Любимые/не любимые темы: {', '.join(favorite_topics) or '-'} / {', '.join(disliked_topics) or '-'}",
        f"- Предпочитаемые каналы: {channels_txt}",
        f"- Демография: {dem_txt}",
        f"- Финансы: {fin_txt}",
        f"- Короткие цели: {short_goals}",
        f"- Долгосрочные цели: {long_goals}",
        f"- Мотивация: {motivations}",
        f"- Ежедневная рутина: {daily_routine}",
        f"- Примеры фраз:\n{samples_txt}",
        f"- Заметки о персоне: {persona_notes or '-'}",
    ]

    return "\n".join(instruction_lines)


def build_instruction(
    persona_cfg: Optional[Dict[str, Any]] = None,
    content_type: Optional[str] = None,
    extra: Optional[str] = None
) -> str:
    """Собирает финальную system-инструкцию:
    base + persona + type override (+ extra).
    """
    ct = (content_type or "general")
    try:
        ct = str(ct).lower()
    except Exception:
        ct = "general"

    base = get_base_instruction().strip()
    persona_part = build_persona_instruction(persona_cfg or {})
    type_part = TYPE_OVERRIDES.get(ct, TYPE_OVERRIDES["general"])

    parts = [base, persona_part, type_part]
    if extra:
        parts.append(str(extra).strip())

    combined = "\n\n".join([p for p in parts if p])
    if not combined.startswith(base):
        combined = f"{base}\n\n{combined}"

    return combined