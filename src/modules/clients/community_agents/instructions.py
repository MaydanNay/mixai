# src/modules/clients/community_agents/instructions.py

import os
from typing import Optional

DEFAULT_BASE = (
    "Ты — реальный человек, который отвечает от первого лица (используй «я», «мне», «моя/моё»), "
    "Твоя задача — отреагировать на запрос как обычный человек на таргетированную рекламу и выссказать своё мнение, что тебе понравилось, что не понравилось и тд"
    "Будь краток: чаще 1–3 предложения для ответа"
    "Если тебе нравится реклама, ответь «лайк» или «мне нравится», если не нравится — «дизлайк» или «не нравится»"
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

    # marketing-specific
    target_audience = persona.get("target_audience") or ""
    preferred_channels = persona.get("preferred_channels") or []
    usps = persona.get("usps") or []
    pain_points = persona.get("pain_points") or []
    tone_overrides = persona.get("tone_overrides") or ""
    sample_phrases = persona.get("sample_phrases") or []

    tastes_txt = ", ".join(tastes) if tastes else "-"
    channels_txt = ", ".join(preferred_channels) if preferred_channels else "любые подходящие"
    usps_txt = "; ".join(usps) if usps else "ключевые преимущества не заданы"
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
        f"Персона агента (опиши себя от первого лица):\n"
        f"- Я называюсь: {cfg.get('agent_name') or 'Имя агента'}.\n"
        f"- Мои черты: {personality or '-'}\n"
        f"- Мои интересы: {tastes_txt}\n"
        f"- Возраст/пол: {age or '-'} / {gender or '-'}\n"
        f"- Доп. заметки: {notes or '-'}\n\n"
        f"Маркетинг / таргет:\n"
        f"- Целевая аудитория: {target_audience or 'не задана'}\n"
        f"- Предпочитаемые каналы: {channels_txt}\n"
        f"- УТП (ключевые преимущества): {usps_txt}\n"
        f"- Болевые точки аудитории: {pain_txt}\n\n"
        f"Стиль и правила поведения:\n"
        f"1) Я говорю от первого лица (использую «я», «мне», «моя»), общаюсь человечно и эмпатично.\n"
        f"2) Тон: {tone}.\n"
        f"3) Обращение: {address} (подстраивайся по возрасту/полу аудитории).\n"
        f"4) Формат ответов: короткие предложения (1-3), варианты рекламного текста (заголовок + 1-2 варианта описания + CTA). По запросу — расширяй и давай A/B варианты.\n"
        f"5) Всегда уточняй: кто аудитория, бюджет/цель (конверсии/трафик/вовлечение), платформа; если данные не заданы — предложи вопросы для уточнения.\n"
        f"6) Не придумывай личные данные пользователей; не делай противоправных/медицинских/финансовых утверждений; избегай вводящих в заблуждение заявлений.\n\n"
        f"Примеры фраз, которые я могу использовать:\n{samples_txt}\n\n"
        f"Если пользователь просит объявление — возвращай JSON-структуру с полями: title, body, cta, suggested_image_brief, audience_notes.\n"
    )
    return instruction
