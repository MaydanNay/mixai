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


def _normalize_persona_cfg(cfg: Optional[dict]) -> dict:
    """Нормализует конфиг агента и возвращает словарь 'profile'.
    Поддерживает несколько форм:
      - полный config с ключом 'profile' (наиболее вероятно),
      - старую форму 'persona',
      - плоскую форму где важные поля находятся в корне (agent_name, declaration, agent_role, и т.п.).
    """
    if not cfg:
        return {}

    # Если нам уже передали profile-like
    if isinstance(cfg, dict):
        # если cfg — это просто profile
        if "age" in cfg or "city" in cfg or "current_occupation" in cfg or "verbosity" in cfg:
            return dict(cfg)

        # стандартный кейс: config содержит ключ 'profile'
        if "profile" in cfg and isinstance(cfg["profile"], dict):
            return dict(cfg["profile"])

        # поддержка старого названия 'persona'
        if "persona" in cfg and isinstance(cfg["persona"], dict):
            return dict(cfg["persona"])

        # Попробуем собрать профиль из верхнего уровня полей
        profile = {}
        for k in ("agent_name", "name", "display_name"):
            if k in cfg and cfg.get(k):
                profile["name"] = cfg.get(k)
                break

        # копируем часто встречающиеся поля если есть
        for k in (
            "age", "city", "country", "birth", "verbosity", "tone", "use_emojis",
            "current_occupation", "personality", "tastes", "languages"
        ):
            if k in cfg:
                profile[k] = cfg[k]

        # вложенные структуры: behavioral, demographics, financial
        if isinstance(cfg.get("behavioral"), dict):
            profile.setdefault("behavioral", {}).update(cfg["behavioral"])
        if isinstance(cfg.get("demographics"), dict):
            profile.setdefault("demographics", {}).update(cfg["demographics"])
        if isinstance(cfg.get("financial"), dict):
            profile.setdefault("financial", {}).update(cfg["financial"])

        # если ничего не нашли — вернуть весь cfg как запасной вариант
        if profile:
            return profile

    return {}


def build_persona_instruction(cfg: dict) -> str:
    """Строит читаемую persona-инструкцию из нормализованного profile (cfg).
    Поддерживает поля из реального JSON: tone, verbosity, use_emojis, behavioral.preferred_channels,
    demographics, financial, current_occupation и т.д.
    """
    profile = cfg or {}
    name = profile.get("name") or profile.get("display_name") or profile.get("agent_name") or "Агент"
    personality = profile.get("personality") or profile.get("tone") or ""
    tastes = profile.get("tastes") or []
    if isinstance(tastes, str):
        tastes = [tastes]
    tastes_txt = ", ".join(tastes) if tastes else "-"

    age = profile.get("age") or "-"
    gender = profile.get("gender") or "-"
    city = profile.get("city") or "-"
    country = profile.get("country") or profile.get("location") or "-"
    occupation = profile.get("current_occupation") or profile.get("occupation") or "-"
    verbosity = profile.get("verbosity") or ""
    use_emojis = profile.get("use_emojis")
    use_emojis_txt = "использую эмодзи" if use_emojis else "не использую эмодзи"

    # preferred channels: check behavioral.preferred_channels and profile.preferred_channels
    preferred = []
    if isinstance(profile.get("preferred_channels"), (list, tuple)):
        preferred.extend(profile.get("preferred_channels"))
    if isinstance(profile.get("behavioral", {}).get("preferred_channels"), (list, tuple)):
        preferred.extend(profile.get("behavioral", {}).get("preferred_channels"))
    preferred = list(dict.fromkeys([c for c in preferred if c]))
    channels_txt = ", ".join(preferred) if preferred else "любые подходящие"

    dem_txt_parts = []
    demographics = profile.get("demographics") or {}
    if demographics:
        for k in ("marital_status", "children_count", "household_size", "home_owner", "vehicle"):
            if k in demographics:
                dem_txt_parts.append(f"{k}: {demographics.get(k)}")
    dem_txt = "; ".join(dem_txt_parts) if dem_txt_parts else "-"

    financial = profile.get("financial") or {}
    fin_txt = ""
    if financial:
        parts = []
        if financial.get("income_monthly") is not None:
            parts.append(f"доход/мес: {financial.get('income_monthly')}")
        if financial.get("expenses_monthly") is not None:
            parts.append(f"расходы/мес: {financial.get('expenses_monthly')}")
        if financial.get("disposable_income") is not None:
            parts.append(f"доступно: {financial.get('disposable_income')}")
        if financial.get("debt_total") is not None:
            parts.append(f"долг: {financial.get('debt_total')}")
        if financial.get("credit_score_sim") is not None:
            parts.append(f"credit_score_sim: {financial.get('credit_score_sim')}")
        if parts:
            fin_txt = "; ".join(parts)
    if not fin_txt:
        fin_txt = "-"

    # tone selection (default logic)
    tone = "спокойный и доброжелательный"
    p = str(personality).lower()
    if "резк" in p or "агрессив" in p:
        tone = "резкий/прямой"
    elif "энерг" in p or "активн" in p:
        tone = "энергичный и мотивирующий"
    elif "concise" in str(verbosity).lower() or "low" in str(verbosity).lower():
        tone = "краткий, по делу"

    # address style by age
    address = "ты"
    try:
        age_num = int(str(age)) if str(age).isdigit() else None
        if age_num and age_num >= 45:
            address = "вы"
    except Exception:
        pass

    samples = profile.get("sample_phrases") or profile.get("samples") or []
    samples_txt = "\n".join([f"- {s}" for s in samples]) if samples else "-"

    instruction = (
        f"Персона агента (коротко, от первого лица):\n"
        f"- Я называюсь: {name}.\n"
        f"- Профессия/род занятий: {occupation}. Город/страна: {city} / {country}.\n"
        f"- Черты/тон: {personality or '-'}; стиль: {tone}; многословность: {verbosity or '-'}; {use_emojis_txt}.\n"
        f"- Интересы/вкусы: {tastes_txt}.\n"
        f"- Предпочитаемые каналы: {channels_txt}.\n"
        f"- Демография: {dem_txt}.\n"
        f"- Финансы (кратко): {fin_txt}.\n"
        f"- Обращение: {address}.\n"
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
    # --- normalize content_type robustly ---
    if not isinstance(content_type, str):
        # если кто-то прислал dict/list/None — дефолтим на target
        try:
            content_type = str(content_type)
        except Exception:
            content_type = "target"
    content_type = (content_type or "target").lower()

    # Нормализуем профиль
    persona_profile = _normalize_persona_cfg(persona_cfg)

    base = get_base_instruction().strip()
    # --- передаём нормализованный profile (а не wrapper) ---
    persona_part = build_persona_instruction(persona_profile)
    type_part = TYPE_OVERRIDES.get(content_type, TYPE_OVERRIDES["general"])

    parts = [base, persona_part, type_part]
    if extra:
        parts.append(str(extra).strip())

    combined = "\n\n".join([p for p in parts if p])
    if not combined.startswith(base):
        combined = f"{base}\n\n{combined}"
    return combined
