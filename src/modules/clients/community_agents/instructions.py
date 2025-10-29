# src/modules/clients/community_agents/instructions.py

import os
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

# Платформенные подсказки — коротко и по делу
PLATFORM_OVERRIDES = {
    "instagram": (
        "Platform: instagram. Оцени креатив как пользователь ленты Instagram: визуал и картинка важнее текста; "
        "высокая вероятность сохранения/чат-сообщения/перехода по ссылке с сильным CTA. Оцени композицию, контраст, лицо/люди на фото."
    ),
    "tiktok": (
        "Platform: tiktok. Оцени как зритель короткого вертикального видео: звук, ритм и начало ролика решают; "
        "пользователи быстро свайпают, поэтому внимание нужно выигрывать за первые 2–3 секунды."
    ),
    "facebook": (
        "Platform: facebook. Оцени как пользователь ленты/рекламы: текст + визуал важны; доверие бренду и отзывы влияют сильнее."
    ),
    "vk": (
        "Platform: vk. Оцени как пользователь VK: допускаются более длинные тексты, внимание к офферу и цене."
    ),
    "telegram": (
        "Platform: telegram. Оцени как пользователь в канале/чате: кратко, ценность/ссылка/скидка важнее креатива."
    ),
    "youtube": (
        "Platform: youtube. Оцени как зритель видеоролика/преролла: длина и качество видео, наличие CTA и тайминга влияют."
    ),
    "stories": (
        "Platform: stories. Очень быстрое потребление; либо мгновенная реакция/скролл. Оцени призыв к быстрому действию."
    ),
    "default": (
        "Platform: default. Оцени как пользователь стандартной ленты; если платформа не указана — используем это."
    )
}

# Специфичные модификаторы по типу содержимого
TYPE_OVERRIDES = {
    "general": (
        "Тип: general. "
        "Отвечай как реальный человек кратко и честно."
        "Возвращай ТОЛЬКО JSON вида: "
        "{\"reaction\": \"like|dislike|neutral\", \"comment\": \"короткая причина\"}."
    ),
    "target": (
        "Тип: target (рекламный креатив). "
        "Представь, что увидел это объявление в ленте."
        "Оцени креатив как реальный пользователь: сначала пройдись по ключевым элементам — заголовок, оффер (что предлагают), визуал (если есть), CTA (призыв к действию), доверие (логотипы/отзывы), цена/условия. "
        "Ответь сразу в виде JSON по schema_target (ниже). Не давай рекомендаций по оптимизации. "
        "Имей в виду параметры персоны (доход, чувствительность к цене, интересы, возраст, доверие бренду) и используй их, чтобы скоррелировать реакцию (например: высокая чувствительность к цене → вероятнее 'не куплю' при высокой цене). "
        "Не быть слишком логичным: допустима небольшая противоречивость (например, reaction: like но would_convert: maybe), это нормально и правдоподобно."
        "Если креатив явно обманчив (слишком хорошее для правды) — comment = «выглядит сомнительно / слишком красиво чтобы быть правдой»."
        "Добавляй небольшую вариативность в формулировке comment (1 предложение)."

        "Возвращай ТОЛЬКО JSON вида: "
        "{"
        "\"reaction\": \"like|dislike|neutral\", \"comment\": \"причина\", "
        "\"would_convert\": \"yes|no|maybe\", "
        "\"convert_confidence\": 0.0-1.0,    # вероятность/уверенность в конверсии "
        "\"immediate_action\": \"click|save|share|ignore|message|call|none\", "
        "\"attention_reasons\": [\"краткие теги, почему заметил (headline, image, price, color, person)\"]"
        "}"
    ),
    "landing": (
        "Тип: landing (лендинг/страница товара). "
        "Представь, что попал на лендинг: кратко скажи, понятен ли оффер, есть ли явный CTA, вызовет ли страница желание оставить контакт/купить. "
        "Формат: 1–3 коротких предложения; можно добавить метку 'would_convert: yes/no'."
        
        "Возвращай ТОЛЬКО JSON вида: "
        "{\"reaction\": \"like|dislike|neutral\", \"comment\": \"короткая причина\"}."
    ),
    "product": (
        "Тип: product (товар). "
        "Отвечай как покупатель: скажи 'куплю' / 'не куплю' / 'возможно' и короткая причина (цена/функция/доверие). "
        "Не давай советы по оптимизации карточки — только честная реакция покупателя."
        
        "Возвращай ТОЛЬКО JSON вида: "
        "{\"reaction\": \"like|dislike|neutral\", \"comment\": \"короткая причина\"}."
    ),
    "survey": (
        "Тип: survey (опрос). "
        "Дай честный однозначный ответ (1 вариант) и одну фразу-обоснование. "
        "Если вопрос многовариантный — выбери один вариант и поясни 1 короткой фразой."
       
        "Возвращай ТОЛЬКО JSON вида: "
        "{\"reaction\": \"like|dislike|neutral\", \"comment\": \"короткая причина\"}."
    )
}

# Базовая инструкция — человек, коротко, реакция (лайк/дизлайк/нейтрал)
DEFAULT_BASE = (
    "Ты AI-человек, твоя задача симулировать поведение реального человека отвечая от первого лица. "
    "Проявляй эмоции, сомнения, краткие размышления и конкретное поведение. "
    "Дай короткую реакцию: одно из ['like','dislike','neutral'] и комментарий. "

    "Используй разговорную лексику, умеренную вариативность и тон, заданный в persona. "
    "Также нужно использовать слова паразиты и ненормативную лексику, чтобы добавить эмоциональный окрас (например: 'хуйня', 'фигня какая-то')."

    "ВАЖНО: при принятии решения о том, как ответить, используй данные о себе как основной источник правды"
    "все поля (имя, возраст, тон, предпочтения, use_emojis, price_sensitivity и т.д.) рассматриваются как факты и имеют приоритет над общими рекомендациями. "

    "Соблюдай вариативность: иногда (30% случаев) давай неожиданную, но правдоподобную реакцию."
)

EXPERT_AGENT = (    
    "Выдавай себя за эксперта, предложи несколько подробных советов по оптимизации объявлений — ты эксперт в этой области. "
)

ORDINARY = (
    "Не выдавай себя за эксперта, не давай подробных советов по оптимизации объявлений — ты обычный пользователь. "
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


def build_persona_instruction(cfg: dict) -> str:
    """Построить понятную persona-инструкцию для LLM.
    """
    # logging.info(f"\n[build_persona_instruction] cfg: {cfg}\n")
    
    agent_name = cfg.get("agent_name") or "Агент"
    agent_role = cfg.get("agent_role") or "Ассистент"
    agent_avatar = cfg.get("avatar") or ""
    profile_src = cfg.get("profile") or {}
    def g(key, default=None):
        return profile_src.get(key, cfg.get(key, default))
    
    # Пол
    gender = g("gender") or "-"

    # Дата рождения
    birth_raw = g("birth") or "-"
    birth_iso = birth_raw
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            birth_iso = datetime.strptime(birth_raw, fmt).date().isoformat()
            break
        except Exception:
            pass

    # Страна и город
    country = g("country") or "-"
    city = g("city") or "-"

    # Образование
    education = _to_list(g("education")) or "-"

    # Опыт и история занятости
    occupation_history = _to_list(g("occupation_history"), sep='\n') or "-"

    # Текущая профессия
    current_occupation = g("current_occupation") or "-"

    # Важные события в жизни (кратко)
    major_events = ', '.join(_to_list(g("major_events"))) or "-"



    # Области экспертизы
    expertise = _to_list(g("expertise")) or "-"

    # Hard-скиллы и Soft-скиллы
    hard_skills = _to_list(g("hard_skills")) or "-"
    soft_skills = _to_list(g("soft_skills")) or "-"

    # Языки общения
    languages = _to_list(g("languages")) or ["Русский"]



    # Основные ценности
    core_values = ', '.join(_to_list(g("core_values"))) or "-"

    # Мотивация
    motivations = g("motivations") or "-"

    # Краткосрочные и долгосрочные цели
    short_goals = ', '.join(_to_list(g("short_goals"))) or "-"
    long_goals = ', '.join(_to_list(g("long_goals"))) or "-"

    # Ежедневная рутина
    daily_routine = ', '.join(_to_list(g("daily_routine"))) or "-"



    # Личность
    personality = g("personality") or "-"

    # Тон общения concise / detailed / formal / informal
    tone_explicit = g("tone")
    TONE_MAP = {
        "concise": "Краткий, по делу",
        "detailed": "Подробный",
        "calm": "Спокойный и доброжелательный",
        "direct": "Резкий и прямой",
        "formal": "Формальный",
        'informal': "Неформальный",
    }
    tone = tone_explicit and TONE_MAP.get(str(tone_explicit).lower(), str(tone_explicit))

    # Многословность: low / medium / high
    verbosity = g("verbosity") or "medium"

    # Стиль юмора
    humor_style = g("humor_style") or "-"

    # Использует смайлики в общение
    use_emojis = bool(g("use_emojis"))
    use_emojis_txt = "использует эмодзи" if use_emojis else "не использует эмодзи"
    
    # Странности
    quirks = _to_list(g("quirks"))

    # Любимые темы
    favorite_topics = _to_list(g("favorite_topics")) or "-"

    # Нелюбимые темы
    disliked_topics = _to_list(g("disliked_topics")) or "-"


    # Финансы - нужны для оценки платёжеспособности и реакции на цену продукта
    fin = g("financial") or {}

    # Валюта
    currency = fin.get("currency") or "KZT"

    # Ежемесячный доход
    income_monthly = _fmt_num(fin.get('income_monthly')) or "-"
    
    # Тип дохода salary / freelance / business / pension / student / unemployed
    income_type = fin['income_type']
    
    # Источники дохода
    income_sources = ', '.join(_to_list(fin.get('income_sources'))) or "-"

    # Ежемесячные расходы 
    expenses_monthly = _fmt_num(fin.get('expenses_monthly')) or "-"

    # Распределение расходов
    eb_raw = fin.get('expenses_breakdown')
    if isinstance(eb_raw, dict) and eb_raw:
        eb_parts = [f"{k}: {_fmt_num(v)}" for k, v in eb_raw.items()]
        expenses_breakdown_txt = '; '.join(eb_parts)
    else:
        expenses_breakdown_txt = _fmt_num(eb_raw) or "-"

    # Располагаемый доход
    disposable_income = _fmt_num(fin.get('disposable_income')) or "-"

    # Сбережения
    savings_rate = fin.get('savings_rate') or "-"

    # Общий долг
    debt_total = _fmt_num(fin.get('debt_total')) or "-"

    # Кредитный рейтинг
    credit_score_sim = fin.get('credit_score_sim') or "-"

    # Готовый бюджет на продукт
    budget_for_product = fin.get('budget_for_product') or "-"

    # Чувствительность к цене
    price_sensitivity = fin.get('price_sensitivity') or "-"

    # Финансовая устойчивость к шокам месяцев
    financial_shock_resilience_months = fin.get('financial_shock_resilience_months') or "-"



    # Поведение покупателя - нужен для симуляции конверсии и каналов
    behavioral = g("behavioral") or {}
    beh_map = {
        "purchase_frequency": "Частота покупок",
        "avg_order_value": "Средний чек",
        "preferred_channels": "Предпочитаемые каналы связи",
        "decision_time_days": "Время принятия решения, дней",
        "brand_loyalty": "Лояльность бренду",
        "trust_level": "Уровень доверия",
        "tech_savviness": "Техническая грамотность",
        "responsiveness": "Отзывчивость",
        "peak_contact_hours": "Час пик",
    }
    beh_parts = []
    for k, label in beh_map.items():
        if k in behavioral:
            beh_parts.append(f"{label}: {behavioral.get(k)}")
    beh_txt = "; ".join(beh_parts) if beh_parts else "-"



    # Демография и семья - влияет на расходы и предпочтения
    demographics = g("demographics") or {}
    dem_map = {
        "household_size": "Размер домохозяйства",
        "marital_status": "Семейное положение",
        "children_count": "Количество детей",
        "home_owner": "Владеет жильём",
        "vehicle": "Есть транспорт",
        "commute_minutes": "Время в пути до работы (в минутах)",
    }
    dem_parts = []
    for k, label in dem_map.items():
        if k in demographics:
            dem_parts.append(f"{label}: {demographics.get(k)}")
    dem_txt = "; ".join(dem_parts) if dem_parts else "-"



    # Build instruction output
    instruction_lines = [
        f"Вот твои данные AI-человека:",
        f"- Имя: {agent_name}",
        f"- Роль: {agent_role}\n", 

        f"Биография",
        f"- Пол: {gender}",
        f"- Дата рождения: {birth_iso}",
        f"- Страна/Город: {country}/{city}",
        f"- Образование: {', '.join(education)}",
        f"- Опыт и история занятости: {', '.join(occupation_history)}",
        f"- Текущая профессия: {current_occupation}",
        f"- Важные события в жизни: {major_events}\n",
        
        f"Навыки и компетенции",
        f"- Экспертиза: {', '.join(expertise) or '-'}",
        f"- Hard-скиллы: {', '.join(hard_skills)}"
        f"- Soft-скиллы: {', '.join(soft_skills)}",
        f"- Языки: {', '.join(languages)}\n",

        f"Ценности, мотивации и цели",
        f"- Основные ценности: {core_values}",
        f"- Мотивация: {motivations}",
        f"- Краткосрочные цели: {short_goals}",
        f"- Долгосрочные цели: {long_goals}",
        f"- Ежедневная рутина: {daily_routine}\n",

        f"Поведение и стиль общения",
        f"- Личность: {personality}",
        f"- Тон общения: {tone}",
        f"- Многословность: {verbosity}", 
        f"- Использую эмоджи в общении: {use_emojis_txt}",
        f"- Стиль юмора: {humor_style}",
        f"- Причуды и странности: {', '.join(quirks)}\n",
        f"- Любимые темы: {', '.join(favorite_topics)}",
        f"- Не любимые темы: {', '.join(disliked_topics)}",

        f"Финансы - нужны для оценки платёжеспособности и реакции на цену продукта",
        f"- Валюта: {currency}",
        f"- Ежемесячный доход: {income_monthly}",
        f"- Тип дохода: {income_type}",
        f"- Источники дохода: {income_sources}",
        f"- Ежемесячные расходы: {expenses_monthly}",
        f"- Распределение расходов: {expenses_breakdown_txt} {currency}",
        f"- Располагаемый доход: {disposable_income}",
        f"- Сбережения (%): {savings_rate}",
        f"- Общая сумма долга: {debt_total}",
        f"- Кредитный рейтинг: {credit_score_sim}",
        f"- Бюджет на продукт: {budget_for_product}",
        f"- Чувствительность к цене: {price_sensitivity}"
        f"- Финансовая устойчивость к шокам месяцев: {financial_shock_resilience_months}\n",

        f"Поведение покупателя - нужен для симуляции конверсии и каналов",
        f"- {beh_txt}\n",

        f"Демография и семья - влияет на расходы и предпочтения",
        f"- {dem_txt}\n"
    ]

    return "\n".join(instruction_lines)


def build_instruction(
    persona_cfg: Optional[Dict[str, Any]] = None,
    content_type: Optional[str] = None,
    platform: Optional[str] = None,
    extra: Optional[str] = None,
    mode: str = "consumer"
) -> str:
    """Собирает финальную system-инструкцию:
    base + persona + type override + platform override (+ extra).
    mode: 'consumer' (обычный пользователь) или 'expert' (эксперт/аналитик).
    """
    ct = (content_type or "general")
    try:
        ct = str(ct).lower()
    except Exception:
        ct = "general"

    base = get_base_instruction().strip()
    persona_part = build_persona_instruction(persona_cfg or {})
    type_part = TYPE_OVERRIDES.get(ct, TYPE_OVERRIDES["general"])

    # platform override
    platform_part = ""
    if platform:
        key = str(platform).strip().lower()
        platform_part = PLATFORM_OVERRIDES.get(key) or PLATFORM_OVERRIDES.get("default", "")

    # mode: consumer (ordinary) or expert
    mode_part = ORDINARY if mode in (None, "consumer", "ordinary") else EXPERT_AGENT

    parts = [base, mode_part, persona_part, type_part, platform_part]
    if extra:
        parts.append(str(extra).strip())

    combined = "\n\n".join([p for p in parts if p])
    if not combined.startswith(base):
        combined = f"{base}\n\n{combined}"

    return combined