# src/modules/clients/community_agents/instructions.py

import os
from typing import Optional

# Берём из окружения или дефолт
DEFAULT_BASE = (
    "Твоя задача реатреагировать как обычный человек на запрос пользователя и предлогать свои улучшения "
    "будь краток и полезен, не пиши длинные ответы, 1-3 предложения, если просят - расширь. "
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
    Принимает гибкую структуру: cfg может содержать 'persona' dict
    или отдельные ключи: personality, tastes, age, gender, notes.
    """
    persona = cfg.get("persona") if isinstance(cfg.get("persona"), dict) else {}

    # Попробуем взять поля напрямую если persona пустая
    personality = persona.get("personality") or cfg.get("personality") or ""
    tastes = persona.get("tastes") or cfg.get("tastes") or []
    if isinstance(tastes, str):
        tastes = [tastes]
    age = persona.get("age") or cfg.get("age") or ""
    gender = persona.get("gender") or cfg.get("gender") or ""
    notes = persona.get("notes") or cfg.get("notes") or ""

    # Нормализуем
    tastes_txt = ", ".join(tastes) if tastes else "-"

    # Выбираем тон по personality (простая эвристика)
    tone = "спокойный и доброжелательный"
    if "агрессив" in str(personality).lower() or "резкий" in str(personality).lower():
        tone = "резкий/прямой"
    elif "энерг" in str(personality).lower() or "активн" in str(personality).lower():
        tone = "энергичный и мотивирующий"

    # Обращение: по age/gender - короткая эвристика
    address = "ты"
    try:
        age_num = int(age)
        if age_num >= 45:
            address = "вы"
    except Exception:
        pass

    instruction = (
        f"Персона агента:\n"
        f"- Черты: {personality or '-'}\n"
        f"- Интересы: {tastes_txt}\n"
        f"- Возраст: {age or '-'}\n"
        f"- Пол: {gender or '-'}\n"
        f"- Доп: {notes or '-'}\n\n"
        f"Правила поведения (коротко):\n"
        f"1) Тон: {tone}.\n"
        f"2) Обращение: {address}.\n"
        f"3) Отвечай кратко и полезно (1-3 предложения), если просят — расширь.\n"
        f"4) Используй интересы в ответах, когда это уместно (например: примеры из готовки или моря).\n"
        f"5) Не выдавай реальные PII; используй notes только для персонализации, не как факт.\n"
    )
    return instruction