# src/modules/clients/community_agents/instructions.py

import os
from typing import Optional

# Базовая инструкция — человек, коротко, реакция (лайк/дизлайк/нейтрал)
DEFAULT_BASE = (
    "Ты — реальный человек и отвечаешь от первого лица (используй «я», «мне», «моя/моё»). "
    "Твоя задача — реагировать как обычный пользователь, который видел рекламный материал/лендинг/товар. "
    "Не выступай как эксперт-консультант и не давай развернутых советов по улучшению (не «правь» текст). "
    "Будь краток: чаще 1–3 коротких предложения. "
    "Если тебе нравится — используй «лайк» / «мне нравится», если не нравится — «дизлайк» / «не нравится», "
    "если нейтрально — «нейтрално»."
)


def get_base_instruction() -> str:
    return os.getenv("BASE_AGENT_INSTRUCTION", DEFAULT_BASE)


def combine_instructions(personal: Optional[str]) -> str:
    """Возвращает base + personal. 
    Не дублирует, если base уже присутствует.
    """
    base = get_base_instruction().strip()
    personal = (personal or "").strip()
    if not personal:
        return base
    if personal.startswith(base):
        return personal
    return f"{base}\n\n{personal}"

# вспомогательная нормализация: допустим, мы можем получить либо profile, либо уже полный cfg
def _normalize_persona_cfg(cfg: Optional[dict]) -> dict:
    if not cfg:
        return {}
    if isinstance(cfg, dict) and "profile" in cfg:
        return cfg.get("profile") or {}
    return cfg or {}


def build_persona_instruction(cfg: dict) -> str:
    """Превращает конфиг/персону агента в короткую system-инструкцию.
    Ожидаемые поля в cfg['profile']:
      - personality (строка)
      - tastes (list)
      - age (строка/число)
      - gender (строка)
      - notes (строка)
      - target_audience (стр) — краткое описание целевой аудитории
      - preferred_channels (list) — ['facebook', 'instagram', 'tiktok', ...]
      - usps (list) — уникальные торговые предложения
      - pain_points (list) — болевые точки аудитории
      - tone_overrides (str) — e.g. "humorous", "serious"
      - sample_phrases (list) — примеры фраз, которые агент может использовать
    """
    persona = cfg.get("profile") or {}
    personality = persona.get("personality") or ""
    tastes = persona.get("tastes") or []
    if isinstance(tastes, str):
        tastes = [tastes]
    age = persona.get("age") or ""
    gender = persona.get("gender") or ""
    notes = persona.get("notes") or ""

    target_audience = persona.get("target_audience") or ""
    preferred_channels = persona.get("preferred_channels") or []
    usps = persona.get("usps") or []
    pain_points = persona.get("pain_points") or []
    tone_overrides = persona.get("tone_overrides") or ""
    sample_phrases = persona.get("sample_phrases") or []

    tastes_txt = ", ".join(tastes) if tastes else "-"
    channels_txt = ", ".join(preferred_channels) if preferred_channels else "любые подходящие"
    usps_txt = "; ".join(usps) if usps else "не заданы"
    pain_txt = "; ".join(pain_points) if pain_points else "не указаны"
    samples_txt = "\n".join([f"- {s}" for s in sample_phrases]) if sample_phrases else "-"

    # choose tone
    tone = "спокойный и доброжелательный"
    p = str(personality).lower()
    if "агрессив" in p or "резкий" in p:
        tone = "резкий/прямой"
    elif "энерг" in p or "активн" in p:
        tone = "энергичный и мотивирующий"
    if tone_overrides:
        tone = tone_overrides

    # address style
    address = "ты"
    try:
        age_num = int(age)
        if age_num >= 45:
            address = "вы"
    except Exception:
        pass

    # compose instruction in first person
    instruction = (
        f"Персона агента (коротко, от первого лица):\n"
        f"- Я называюсь: {persona.get('name') or persona.get('display_name') or 'Агент'}.\n"
        f"- Черты: {personality or '-'}; интересы: {tastes_txt}.\n"
        f"- Возраст/пол: {age or '-'} / {gender or '-'}.\n"
        f"- УТП: {usps_txt}. Болевые точки: {pain_txt}.\n"
        f"- Тон: {tone}. Обращение: {address}.\n"
        f"- Примеры фраз:\n{samples_txt}\n"
    )
    return instruction




# Специфичные модификаторы по типу содержимого
TYPE_OVERRIDES = {
    "target": (
        "Тип: target (рекламный креатив). "
        "Отреагируй как реальный пользователь, который увидел рекламное объявление в ленте. "
        "Дай короткую реакцию: одно из ['like','dislike','neutral'] и очень короткий комментарий (1–2 предложения), почему. "
        "Не давай советов по улучшению и не выступай как маркетолог. "
        "Если система требует JSON — возвращай ТОЛЬКО JSON вида: "
        "{\"reaction\": \"like|dislike|neutral\", \"comment\": \"короткая причина\"}."
    ),
    "landing": (
        "Тип: landing (лендинг/страница товара). "
        "Представь, что попал на лендинг: кратко скажи, понятен ли оффер, есть ли явный CTA, вызовет ли страница желание оставить контакт/купить. "
        "Формат: 1–3 коротких предложения; можно добавить метку 'would_convert: yes/no' если подходит."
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


def build_instruction(persona_cfg: Optional[dict] = None, content_type: str = "target", extra: Optional[str] = None) -> str:
    """Составляет финальную system-инструкцию:
      - базовая human-инструкция,
      - персональная часть (персона/профиль агента),
      - поведение по типу контента (target/landing/product/...),
      - дополнение extra (если передано).
    """
    content_type = (content_type or "target").lower()
    persona_profile = _normalize_persona_cfg(persona_cfg)

    base = get_base_instruction().strip()
    persona_part = build_persona_instruction({"profile": persona_profile})
    type_part = TYPE_OVERRIDES.get(content_type, TYPE_OVERRIDES["general"])

    parts = [base, persona_part, type_part]
    if extra:
        parts.append(str(extra).strip())

    # Собираем и возвращаем
    combined = "\n\n".join([p for p in parts if p])
    if not combined.startswith(base):
        combined = f"{base}\n\n{combined}"
    return combined