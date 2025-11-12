# src/modules/clients/community_agents/agents_data.py

import re
import json
import logging
import html as _html
from typing import Any, Dict, List, Optional

from src.modules.clients.community_agents.utils import _extract_normalized_section, normalize_any_list, to_bool, to_float_or_none, to_int_or_none

def _normalize_section(section, nested_key: Optional[str] = None) -> dict:
    """Возвращает dict для секции agent_data.
    - Если section is dict: вернёт section[nested_key] (если nested_key указан и
      это dict или список с первым dict), иначе сам section.
    - Если section is list: попробует найти первый dict; затем аналогично.
    - Иначе — {}.
    """
    if isinstance(section, dict):
        if nested_key:
            v = section.get(nested_key)
            if isinstance(v, dict):
                return v
            if isinstance(v, list):
                first = next((item for item in v if isinstance(item, dict)), None)
                if first:
                    return first
            return section
        return section
    if isinstance(section, list):
        first = next((item for item in section if isinstance(item, dict)), None)
        if first:
            if nested_key:
                v = first.get(nested_key)
                if isinstance(v, dict):
                    return v
                if isinstance(v, list):
                    first2 = next((item for item in v if isinstance(item, dict)), None)
                    if first2:
                        return first2
                    return first
                return first
            return first
    return {}



def get_all_agent_data(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Извлекает широкий набор полей из конфигурации агента (cfg).
    Возвращает словарь с нормализованными значениями.
    """
    out: Dict[str, Any] = {}

    if not cfg:
        cfg = {}

    # meta поля
    meta = cfg.get("meta") or {}
    out["agent_id"] = meta.get("agent_id")
    out["created_at"] = meta.get("created_at")
    out["created_at_iso"] = meta.get("created_at_iso")

    # Основные данные агента
    out["agent_name"] = cfg.get("agent_name")
    out["agent_role"] = cfg.get("agent_role")
    out["agent_profile"] = cfg.get("agent_profile")
    out["agent_avatar"] = cfg.get("agent_avatar")

    agent_data = cfg.get("agent_data") or {}

 
    
    # ---------------- Демография ----------------
    dem = agent_data.get("demographics") or {}

    # Наличие жилья и авто
    home_owner = to_bool(dem.get("home_owner"))
    if home_owner is True:
        home_owner = "Владеет жильём"
    else:
        home_owner = "Не владеет жильём"
    vehicle = to_bool(dem.get("vehicle"))
    if vehicle is True:
        vehicle = "Имеет автомобиль"
    else:
        vehicle = "Не имеет автомобиль"

    out["demographics"] = {
        # Возраст и дата рождения
        "age": to_int_or_none(dem.get("age")),
        "birth": dem.get("birth") or None,
        # Пол
        "gender": dem.get("gender") or None,
        # Страна, область и город
        "country": dem.get("country") or None,
        "region": dem.get("region") or None,
        "city": dem.get("city") or None,
        # Локальность
        "locale": dem.get("locale") or None,
        "primary_currency": dem.get("primary_currency") or None,
        "timezone": dem.get("timezone") or None,
        # Семейное положение и кол-во детей
        "marital_status": dem.get("marital_status") or None,
        "children_count": to_int_or_none(dem.get("children_count")),
        # Образование 
        "education_level": dem.get("education_level") or None,
        "education": normalize_any_list(dem.get("education") or []),
        # Хобби
        "hobbies": normalize_any_list(dem.get("hobbies") or []),
        # Наличие жилья и авто
        "home_owner": home_owner,
        "vehicle": vehicle,
        # Семейное древо
        "family_tree": normalize_any_list(dem.get("family_tree") or []),
    }



    # ---------------- Психология ----------------
    psy = agent_data.get("psychology") or {}
    personality = psy.get("personality") or {}
    big5 = personality.get("big5") or {}
    out["psychology"] = {
        # Религия и мировоззрение
        "religion": psy.get("religion"),
        "worldview": psy.get("worldview"),
        # Основные ценности и моральнын принципы
        "core_values": normalize_any_list(psy.get("core_values") or []),
        "moral_principles": normalize_any_list(psy.get("moral_principles") or []),
        # Самооценка
        "self_concept": psy.get("self_concept"),
        # Страхи
        "fears": normalize_any_list(psy.get("fears") or []),
        # Мечта и мотивация
        "dream": psy.get("dream"),
        "motivations": normalize_any_list(psy.get("motivations") or []),
        # Достижения
        "achievements": normalize_any_list(psy.get("achievements") or []),
        # Характер и темперамент
        "character": psy.get("character"),
        "temperament": psy.get("temperament"),
        # Большая пятерка
        "personality_big5": {
            "openness": to_float_or_none(big5.get("openness")),
            "conscientiousness": to_float_or_none(big5.get("conscientiousness")),
            "extraversion": to_float_or_none(big5.get("extraversion")),
            "agreeableness": to_float_or_none(big5.get("agreeableness")),
            "neuroticism": to_float_or_none(big5.get("neuroticism")),
        },
        # Ценности
        "personality_values": normalize_any_list(personality.get("values") or []),
        # Странности
        "personality_quirks": normalize_any_list(personality.get("quirks") or []),
        # Преимущества и недостатки
        "advantages": normalize_any_list(psy.get("advantages") or []),
        "disadvantages": normalize_any_list(psy.get("disadvantages") or []),
    }



    # ---------------- Физическое ----------------
    ph = agent_data.get("physical_health") or {}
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
        # Рост и вес
        "height_cm": height,
        "weight_kg": weight,
        # Индекс массы тела и категория
        "bmi": bmi,
        "bmi_category": ph.get("bmi_category") or None,
        # Рост волос
        "hair_growth": normalize_any_list(ph.get("hair_growth") or []),
        # Инвалидность, аллергия и хронические заболевания
        "disabilities": normalize_any_list(ph.get("disabilities") or []),
        "allergies": normalize_any_list(ph.get("allergies") or []),
        "chronic_conditions": normalize_any_list(ph.get("chronic_conditions") or []),
        # Здоровые и вредные привычки
        "healthy_habits": normalize_any_list(ph.get("healthy_habits") or []),
        "bad_habits": normalize_any_list(ph.get("bad_habits") or []),
    }



    # ---------------- Опыт ----------------
    norm_exp = _normalize_section(agent_data.get("experience"), nested_key="experience")
    exp = _extract_normalized_section(norm_exp, "experience")
    capabilities = exp.get("capabilities") or {}
    employment = exp.get("employment") or {}
    typical_active_hours = exp.get("typical_active_hours") or {}

    out["experience"] = {
        # Экспертиза
        "expertise": normalize_any_list(exp.get("expertise") or []),
        # Интеллект
        "intelligence": normalize_any_list(capabilities.get("intelligence") or []),
        # Языки
        "languages": normalize_any_list(capabilities.get("languages") or []),
        # Навыки
        "skills": normalize_any_list(capabilities.get("skills") or []),
        "hard_skills": normalize_any_list(exp.get("hard_skills") or []),
        "soft_skills": normalize_any_list(exp.get("soft_skills") or []),
        # Используемые инструменты
        "tools_used_by": normalize_any_list(exp.get("tools_used_by") or []),
        # Сертификация
        "certifications": normalize_any_list(exp.get("certifications") or []),
        # Доступность
        "availability": normalize_any_list(exp.get("availability") or []),
        # Заметки о выводах
        "inference_notes": normalize_any_list(exp.get("inference_notes") or []),
        # Текущая профессия
        "current_occupation": employment.get("current_occupation") or None,
        # Профессия и отрасль
        "occupation_industry": employment.get("occupation_industry") or None,
        # Диапозон дохода
        "income_range": employment.get("income_range") or None,
        # История занятости
        "occupation_history": normalize_any_list(employment.get("occupation_history") or []),
        # Ежедневная рутина
        "daily_routine": typical_active_hours.get("daily_routine") or None,
        # Поведение в выходные
        "weekend_behavior": typical_active_hours.get("weekend_behavior") or None,
        # Шаблоны отпуска
        "vacation_patterns": normalize_any_list(typical_active_hours.get("vacation_patterns") or []),
    }



    # ---------------- Поведение ----------------
    beh = agent_data.get("behavioral") or {}
    behavioral = beh.get("behavioral") or {}

    out["behavioral"] = {
        # Типичный стиль ответа
        "typical_response_style": behavioral.get("typical_response_style") or None,
        # Время взаимодействия 
        "engagement_times": normalize_any_list(behavioral.get("engagement_times") or []),
        # Медиана задержки ответа в секундах
        "response_latency_seconds_median": to_int_or_none(behavioral.get("response_latency_seconds_median")),
        # Коэффициент вовлеченности
        "engagement_rate": to_float_or_none(behavioral.get("engagement_rate")),
        # Факторы влияющие на принятие решений
        "drivers_of_decision": normalize_any_list(behavioral.get("drivers_of_decision") or []),
        # Внешние факторы и триггеры убеждения
        "external_factors": normalize_any_list(behavioral.get("external_factors") or []),
        "persuasion_triggers": normalize_any_list(behavioral.get("persuasion_triggers") or []),
        # Постоянные потребности
        "ongoing_needs": behavioral.get("ongoing_needs") or None,
        # Время принятия решения в днях
        "decision_time_days": to_int_or_none(behavioral.get("decision_time_days")),
        # Лояльность к бренду
        "brand_loyalty": behavioral.get("brand_loyalty") or None,
        # Уровень доверия
        "trust_level": to_float_or_none(behavioral.get("trust_level")),
        # Техническая подкованность
        "tech_savviness": behavioral.get("tech_savviness") or None,
        # Отзывчивость
        "responsiveness": behavioral.get("responsiveness") or None,
        # Пиковые часы контакта
        "peak_contact_hours": normalize_any_list(behavioral.get("peak_contact_hours") or []),
        # Предпочтительные каналы
        "preferred_channels": normalize_any_list(beh.get("preferred_channels") or []),
        # Повседневная жизнь
        "daily_life": normalize_any_list(beh.get("daily_life") or []),
        # Отношения и предпорачтения
        "relationships": normalize_any_list(beh.get("relationships") or []),
        "preferences_and_tastes": {
            "clothing_style": beh.get("preferences_and_tastes", {}).get("clothing_style") or [],
            "favorite_topics": normalize_any_list(beh.get("preferences_and_tastes", {}).get("favorite_topics") or []),
            "disliked_topics": normalize_any_list(beh.get("preferences_and_tastes", {}).get("disliked_topics") or []),
            "favorite_number": normalize_any_list(beh.get("preferences_and_tastes", {}).get("favorite_number") or []),
            "disliked_number": normalize_any_list(beh.get("preferences_and_tastes", {}).get("disliked_number") or []),
            "favorite_color": normalize_any_list(beh.get("preferences_and_tastes", {}).get("favorite_color") or []),
            "disliked_color": normalize_any_list(beh.get("preferences_and_tastes", {}).get("disliked_color") or []),
            "favorite_brands": normalize_any_list(beh.get("preferences_and_tastes", {}).get("favorite_brands") or []),
            "disliked_brands": normalize_any_list(beh.get("preferences_and_tastes", {}).get("disliked_brands") or []),
            "favorite_foods": normalize_any_list(beh.get("preferences_and_tastes", {}).get("favorite_foods") or []),
            "disliked_foods": normalize_any_list(beh.get("preferences_and_tastes", {}).get("disliked_foods") or []),
            "favorite_media": normalize_any_list(beh.get("preferences_and_tastes", {}).get("favorite_media") or []),
        },
    }


    # ---------------- Социология ----------------
    norm_soc = _normalize_section(agent_data.get("sociology"), nested_key="sociology")
    soc = _extract_normalized_section(norm_soc, "sociology")
    communication = soc.get("communication")
    if isinstance(communication, list):
        first_dict = next((c for c in communication if isinstance(c, dict)), None)
        communication = first_dict or {}
    elif communication is None:
        communication = {}

    social_and_relationships = soc.get("social_and_relationships") or {}

    # Эмодзи в общении
    use_emojis = to_bool(communication.get("use_emojis"))
    if use_emojis is True:
        use_emojis = "Использует эмодзи в общении"
    else:
        use_emojis = "Не использует эмодзи в общении"

    out["sociology"] = {
        # Коммуникация
        "communication": {
            # Тон общения
            "tone": communication.get("tone") or None,
            # Стиль общения
            "communication_style": communication.get("communication_style") or None,
            # Стиль юмора
            "humor_style": communication.get("humor_style") or None,
            # Многословность
            "verbosity": communication.get("verbosity") or None,
            # Использование эмодзи
            "use_emojis": use_emojis,
            # Распределение задержки ответа
            "response_latency_distribution": normalize_any_list(communication.get("response_latency_distribution") or []),
            # ПОД ВОПРОСОМ
            "message_length_distribution": normalize_any_list(communication.get("message_length_distribution") or []),
            # Онлайн присутствие
            "online_presence": normalize_any_list(communication.get("online_presence") or []),
            # Склонность задавать вопросы 
            "ask_question_propensity": to_float_or_none(communication.get("ask_question_propensity")),
            # Примеры стилей сообщений
            "message_style_examples": normalize_any_list(communication.get("message_style_examples") or []),
        },

        # --- Социальные отношения ---
        "social_and_relationships": {
            # Семейная структура
            "family_structure": normalize_any_list(social_and_relationships.get("family_structure") or []),
            # Размер социального круга
            "social_circle_size": normalize_any_list(social_and_relationships.get("social_circle_size") or []),
            # Социальная поддержка оценка
            "social_support_score": to_float_or_none(social_and_relationships.get("social_support_score")),
            # Инфлюенсеры
            "influencers": normalize_any_list(social_and_relationships.get("influencers") or []),
            # Разнообразие сетей
            "network_diversity": to_float_or_none(social_and_relationships.get("network_diversity")),
            # Переходный балл
            "bridging_score": to_float_or_none(social_and_relationships.get("bridging_score")),
            # Воспринимаемый статус в сообществе
            "perceived_status_in_community": social_and_relationships.get("perceived_status_in_community") or None,
            # Гражданская активность
            "civic_engagement": normalize_any_list(social_and_relationships.get("civic_engagement") or []),
            # Роли сообщества
            "community_roles": normalize_any_list(social_and_relationships.get("community_roles") or []),
            # Членство
            "memberships": normalize_any_list(social_and_relationships.get("memberships") or []),
            # Частота встреч
            "meeting_frequency": social_and_relationships.get("meeting_frequency") or None,
            # Мобильность
            "mobility": normalize_any_list(social_and_relationships.get("mobility") or []),
            # Стигматизация или дискриминация флаги
            "stigma_or_discrimination_flags": normalize_any_list(social_and_relationships.get("stigma_or_discrimination_flags") or []),
            # Примечания
            "notes": social_and_relationships.get("notes") or None,
        },
    }



    # ---------------- Финансы ----------------
    norm_fin = _normalize_section(agent_data.get("financial"), nested_key="financial")
    fin = _extract_normalized_section(norm_fin, "financial")

    income = fin.get("income") or {}
    expenses = fin.get("expenses") or {}
    savings_block = fin.get("savings") or {}
    assets = fin.get("assets") or {}
    liabilities = fin.get("liabilities") or {}
    credit_behavior = fin.get("credit_behavior") or {}
    investments = fin.get("investments") or {}
    insurance = fin.get("insurance") or {}
    retirement = fin.get("retirement") or {}
    goals = fin.get("goals") or {}

    bankruptcy_flag = to_bool(credit_behavior.get("bankruptcy_flag"))
    if bankruptcy_flag is True:
        bankruptcy_flag = "Был случай банкротства"
    else:
        bankruptcy_flag = "Не было случаев банкротства"

    out["financial"] = {
        # Доход
        "income": {
            # Валюта
            "currency": income.get("currency"),
            # Период дохода
            "income_period": income.get("income_period"),
            # Ежемесячный доход
            "income_monthly": to_float_or_none(income.get("income_monthly")),
            # Годовой доход
            "income_annual": to_float_or_none(income.get("income_annual")),
            # Тип дохода
            "income_type": income.get("income_type"),
            # Уверенность в доходах
            "income_confidence": to_float_or_none(income.get("income_confidence")),
            # Источники дохода
            "income_sources": normalize_any_list(income.get("income_sources") or []),
            # Налоговая оценочная ставка
            "tax_rate_estimated": to_float_or_none(income.get("tax_rate_estimated")),
            # Ежемячные налоги
            "taxes_monthly": to_float_or_none(income.get("taxes_monthly")),
            # Ежемесячный чистый доход
            "net_income_monthly": to_float_or_none(income.get("net_income_monthly")),
            # Ежемесячный распологаемый доход
            "disposable_income_monthly": to_float_or_none(income.get("disposable_income_monthly")),
        },

        # Расходы
        "expenses": {
            # Ежемесячные расходы
            "expenses_monthly": to_float_or_none(expenses.get("expenses_monthly")),
            # Распределения расходов
            "expenses_breakdown": normalize_any_list(expenses.get("expenses_breakdown")),
            # Ежемесячные фиксированные и переменные расходы
            "fixed_expenses_monthly": to_float_or_none(expenses.get("fixed_expenses_monthly")),
            "variable_expenses_monthly": to_float_or_none(expenses.get("variable_expenses_monthly")),
            # Чувствительность к цене
            "price_sensitivity": fin.get("price_sensitivity") or expenses.get("price_sensitivity"),
        },

        # Сбережения
        "savings": {
            # Сбережения
            "savings": to_float_or_none(savings_block.get("savings")),
            # Коэффициент сбережений
            "savings_rate": to_float_or_none(savings_block.get("savings_rate")),
            # Резервный фонд (отложенная сумма для чрезвычайных ситуациий)
            "emergency_fund": to_float_or_none(savings_block.get("emergency_fund")),
            # Финансовая устойчивость к шокам в месяцах
            "financial_shock_resilience_months": to_float_or_none(savings_block.get("financial_shock_resilience_months")),
        },

        # Активы
        "assets": {
            "items": normalize_any_list(assets.get("items") or []),
            "assets_total": to_float_or_none(assets.get("assets_total")),
        },

        # Обязательства
        "liabilities": {
            "items": normalize_any_list(liabilities.get("items") or []),
            # Общая сумма долга
            "debt_total": to_float_or_none(liabilities.get("debt_total")),
            # Ежемесячный платеж по долгу
            "monthly_debt_payment": to_float_or_none(liabilities.get("monthly_debt_payment")),
            # Отношение долга к доходу
            "debt_to_income_ratio": to_float_or_none(liabilities.get("debt_to_income_ratio")),
        },

        # Кредитное поведение
        "credit_behavior": {
            # Кредитная оценка SIM
            "credit_score_sim": to_float_or_none(credit_behavior.get("credit_score_sim")),
            # Кредитная история в годах
            "credit_history_years": to_float_or_none(credit_behavior.get("credit_history_years")),
            # Флаг банкротства
            "bankruptcy_flag": bankruptcy_flag,
            # Cклонность к получению кредита
            "propensity_to_take_credit": to_float_or_none(credit_behavior.get("propensity_to_take_credit")),
            # Частота заявок на кредит в год
            "loan_application_frequency_per_year": to_int_or_none(credit_behavior.get("loan_application_frequency_per_year")),
            # Средний размер кредита
            "avg_loan_size": to_float_or_none(credit_behavior.get("avg_loan_size")),
            # Максимально допустимая доля ежемесячного платежа
            "max_acceptable_monthly_payment_fraction": to_float_or_none(credit_behavior.get("max_acceptable_monthly_payment_fraction")),
            # Доступ к микрокредитам
            "microloan_access": normalize_any_list(credit_behavior.get("microloan_access")),
            # Доступ к неформальному кредитованию
            "informal_credit_access": normalize_any_list(credit_behavior.get("informal_credit_access")),
            # События по кредитам
            "loan_events": normalize_any_list(credit_behavior.get("loan_events")),
            # Последние заявки на кредит
            "recent_loan_applications": normalize_any_list(credit_behavior.get("recent_loan_applications") or []),
            # Оценка вероятности одобрения
            "approval_likelihood_estimate": to_float_or_none(credit_behavior.get("approval_likelihood_estimate")),
            # Вероятность дефолта
            "default_probability": to_float_or_none(credit_behavior.get("default_probability")),
            # Предпочтительные типы кредитов
            "preferred_loan_types": normalize_any_list(credit_behavior.get("preferred_loan_types") or []),
            # CO-подписант доступен
            "co_signer_available": to_bool(credit_behavior.get("co_signer_available")),
            # Максимально доступный кредит
            "max_affordable_loan": to_float_or_none(credit_behavior.get("max_affordable_loan")),
        },

        # Инвестиции
        "investments": {
            # Стоимость портфеля
            "portfolio_value": to_float_or_none(investments.get("portfolio_value")),
            # Инвестиционные предпочтения
            "investment_preferences": normalize_any_list(investments.get("investment_preferences") or []),
            # Толерантность к риску
            "risk_tolerance": investments.get("risk_tolerance"),
            # Оценка риска
            "risk_score": to_float_or_none(investments.get("risk_score")),
        },

        # Страхование
        "insurance": {
            # Здоровье
            "health": to_bool(insurance.get("health")),
            # Жизнь
            "life": to_bool(insurance.get("life")),
            # Собственность
            "property": to_bool(insurance.get("property")),
            # Общий объем покрытия
            "coverage_total": to_float_or_none(insurance.get("coverage_total")),
        },

        # Пенсия / Выход на пенсию
        "retirement": {
            # Пенсионные счета
            "retirement_accounts": normalize_any_list(retirement.get("retirement_accounts") or []),
            # Цель пенсионных накоплений
            "retirement_savings_target": to_float_or_none(retirement.get("retirement_savings_target")),
        },

        # Цель
        "goals": {
            # Финансовые цели
            "financial_goals": normalize_any_list(goals.get("financial_goals") or []),
        },
    }



    # ---------------- Память ----------------
    norm_memory = _normalize_section(agent_data.get("memory"), nested_key="memory")
    memory = _extract_normalized_section(norm_memory, "memory")

    out["memory"] = {
        # Важные события
        "major_events": normalize_any_list(memory.get("major_events") or []),
        # Лучшие события
        "top_events": normalize_any_list(memory.get("top_events") or []),
        # Худшие события
        "worst_events": normalize_any_list(memory.get("worst_events") or []),
        # Автобиографические факты
        "autobiographical_facts": normalize_any_list(memory.get("autobiographical_facts") or []),
        # Цели и задачи
        "goals_and_tasks": normalize_any_list(memory.get("goals_and_tasks") or []),
        # Навыки и умения
        "conversation_snippets": normalize_any_list(memory.get("conversation_snippets") or []),
        # Журналы привычек
        "habit_logs": normalize_any_list(memory.get("habit_logs") or []),
        # Инциденты со здоровьем
        "health_incidents": normalize_any_list(memory.get("health_incidents") or []),
        # Финансовые воспоминания
        "financial_memories": normalize_any_list(memory.get("financial_memories") or []),
        # Социальные снимки
        "social_snapshots": normalize_any_list(memory.get("social_snapshots") or []),
        # Вехи навыков
        "skill_milestones": normalize_any_list(memory.get("skill_milestones") or []),
        # Подсказки для извлечения
        "retrieval_cues": normalize_any_list(memory.get("retrieval_cues") or []),
    }



    # ---------------- Приват ----------------
    norm_private = _normalize_section(agent_data.get("private"), nested_key="private")
    private = _extract_normalized_section(norm_private, "private")

    out["private"] = {
        "secrets": normalize_any_list(private.get("secrets") or []),
        "sexual_history": normalize_any_list(private.get("sexual_history") or []),
        "mental_and_trauma": normalize_any_list(private.get("mental_and_trauma") or []),
        "other_private_questions": normalize_any_list(private.get("other_private_questions") or []),
    }

    # out["raw_config"] = cfg

    return out
