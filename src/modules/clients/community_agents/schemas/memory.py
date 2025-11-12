import json
from datetime import datetime
from zoneinfo import ZoneInfo

now_almaty = datetime.now(ZoneInfo("Asia/Almaty")).isoformat() 

async def get_memory_schema(count, profile):
    type = "memory"
    system_instruction_memory = f"""
        Ты — генератор полных данных памяти агента.
        Вход: JSON-объект profile (полный профиль агента), который нужно проанализировать.
        Задача: на основе profile сгенерировать ТОЛЬКО JSON-объект(ы) соответствующие схеме {type}.
        Возвращай ровно {count} объектов внутри поля \"{type}\" — т.е. объект {{ \"{type}\": [...] }}.

        Правила:
        - Числовые значения в пределах логичных диапазонов.
        - Даты в формате YYYY-MM-DD либо ISO 8601 для временных меток.
        - Помни про приватность: помечай чувствительные элементы флагом `sensitive`.
        - Добавляй metadata.generated_on (ISO 8601) и metadata.confidence (0-1).
        - Включай параметры извлечения/забывания: forgetting_half_life_days, retention_score и salience для событий.
        - Используй данные из profile (core, experience, behavioral, sociology, financial) для приоритета и наполнения памяти.
        - Если чего-то не хватает, делай реалистичные предположения и записывай их в metadata.inference_notes.

        profile:\n {json.dumps(profile, ensure_ascii=False)}
    """

    schema_memory = {
        "type": "object",
        "required": [
            "events", "autobiographical_facts", "goals_and_tasks", "conversation_snippets", "habit_logs", 
            "health_incidents", "financial_memories", "social_snapshots", "skill_milestones", "retrieval_cues"
        ],
        "additionalProperties": False,
        "properties": {
            # Эпизодические события
            "events": {
                "type": "object",
                "required": ["major_events", "top_events", "worst_events"],
                "additionalProperties": False,
                "properties": {
                    # Важные события
                    "major_events": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "date", "title", "description", "importance", "salience", "tags", "sensitive", "source"],
                            "additionalProperties": False,
                            "properties": {
                                "id": {"type": "string"},
                                # Дата
                                "date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                                # Название
                                "title": {"type": "string"},
                                # Описание
                                "description": {"type": "string"},
                                # Значимость
                                "importance": {"type": "integer", "minimum": 1, "maximum": 10},
                                # Выдача
                                "salience": {"type": "number", "minimum": 0, "maximum": 1},
                                # Теги
                                "tags": {"type": "array", "items": {"type": "string"}},
                                # Чувствительный
                                "sensitive": {"type": "boolean"},
                                # Источник
                                "source": {"type": "string"},
                            }
                        }
                    },

                    # Лучшие и худшие события
                    "top_events": {"type": "array", "items": {"type": "string"}},
                    "worst_events": {"type": "array", "items": {"type": "string"}}
                }
            },

            # Автобиографические факты
            "autobiographical_facts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["fact", "since", "confidence", "source"],
                    "additionalProperties": False,
                    "properties": {
                        # Факт
                        "fact": {"type": "string"},
                        # С тех пор как
                        "since": {"type": ["string", "null"], "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                        # Уверенонсть
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                        # Источник
                        "source": {"type": "string"}
                    }
                }
            },

            # Задачи и цели
            "goals_and_tasks": {
                "type": "object",
                "required": ["short_goals", "long_goals"],
                "additionalProperties": False,
                "properties": {
                    # Краткосрочные цели
                    "short_goals": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "title", "created_on", "due_date", "progress", "priority", "notes", "salience"],
                            "additionalProperties": False,
                            "properties": {
                                "id": {"type": "string"},
                                # Название
                                "title": {"type": "string"},
                                # Создано в
                                "created_on": {"type": "string"},
                                # Срок оплаты
                                "due_date": {"type": ["string", "null"], "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                                # Прогресс
                                "progress": {"type": "number", "minimum": 0, "maximum": 100},
                                # Приоритет
                                "priority": {"type": "string", "enum": ["low", "medium", "high"]},
                                # Примечания
                                "notes": {"type": ["string", "null"]},
                                # Выдача
                                "salience": {"type": "number", "minimum": 0, "maximum": 1}
                            }
                        }
                    },

                    # Долгосрочные цели
                    "long_goals": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "title", "target_date", "progress", "priority", "notes", "salience"],
                            "additionalProperties": False,
                            "properties": {
                                "id": {"type": "string"},
                                # Название
                                "title": {"type": "string"},
                                # Целевая дата
                                "target_date": {"type": ["string", "null"], "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                                # Прогресс
                                "progress": {"type": "number", "minimum": 0, "maximum": 100},
                                # Приоритет
                                "priority": {"type": "string", "enum": ["low", "medium", "high"]},
                                # Примечания
                                "notes": {"type": ["string", "null"]},
                                # Выдача
                                "salience": {"type": "number", "minimum": 0, "maximum": 1}
                            }
                        }
                    }
                }
            },

            # Фрагменты разговоров
            "conversation_snippets": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["date", "interlocutor", "snippet", "intent", "sentiment", "sensitive", "tags"],
                    "additionalProperties": False,
                    "properties": {
                        # Дата
                        "date": {"type": "string"},
                        # Собеседник
                        "interlocutor": {"type": ["string", "null"]},
                        # Фрагмент
                        "snippet": {"type": "string"},
                        # Намерение
                        "intent": {"type": ["string", "null"]},
                        # Чувство
                        "sentiment": {"type": ["string", "null"]},
                        # Чувствительный
                        "sensitive": {"type": "boolean"},
                        # Теги
                        "tags": {"type": "array", "items": {"type": "string"}}
                    }
                }
            },

            # Журналы привычек
            "habit_logs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["habit", "frequency", "streak_days", "last_performed", "notes", "salience"],
                    "additionalProperties": False,
                    "properties": {
                        # Привычка
                        "habit": {"type": "string"},
                        # Частота
                        "frequency": {"type": "string"},
                        # Дни подряд
                        "streak_days": {"type": ["integer", "null"], "minimum": 0},
                        # Последнее выполнение
                        "last_performed": {"type": ["string", "null"], "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                        # Примечания
                        "notes": {"type": ["string", "null"]},
                        # Выдача
                        "salience": {"type": "number", "minimum": 0, "maximum": 1}
                    }
                }
            },

            # Инциденты, связанные со здоровьем
            "health_incidents": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["date", "description", "severity", "sensitive", "follow_up_needed"],
                    "additionalProperties": False,
                    "properties": {
                        # Дата
                        "date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                        # Описание
                        "description": {"type": "string"},
                        # Суровость
                        "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                        # Чувствительный
                        "sensitive": {"type": "boolean"},
                        # Требуется продолжение
                        "follow_up_needed": {"type": "boolean"}
                    }
                }
            },

            # Финансовые воспоминания
            "financial_memories": {
                "type": "object",
                "required": ["major_purchases", "missed_payments", "last_credit_event"],
                "additionalProperties": False,
                "properties": {
                    # Крупные покупки
                    "major_purchases": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["date", "amount", "currency", "description", "tags"],
                            "additionalProperties": False,
                            "properties": {
                                # Дата
                                "date": {"type": "string"},
                                # Количество
                                "amount": {"type": "number"},
                                # Валюта
                                "currency": {"type": "string"},
                                # Описание
                                "description": {"type": "string"},
                                # Теги
                                "tags": {"type": "array", "items": {"type": "string"}}
                            }
                        }
                    },

                    # Пропущенные платежи
                    "missed_payments": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["date", "amount", "instrument", "resolved"],
                            "additionalProperties": False,
                            "properties": {
                                # Дата
                                "date": {"type": "string"},
                                # Количество
                                "amount": {"type": "number"},
                                # Инструмент
                                "instrument": {"type": "string"},
                                # Решенный
                                "resolved": {"type": "boolean"}
                            }
                        }
                    },

                    # Последнее кредитное событие
                    "last_credit_event": {
                        "type": "object",
                        "required": ["date", "amount", "currency", "description"],
                        "additionalProperties": False,
                        "properties": {
                            # Дата
                            "date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                            # Количество
                            "amount": {"type": "number"},
                            # Валюта
                            "currency": {"type": "string"},
                            # Описание
                            "description": {"type": "string"}
                        },
                    }
                }
            },

            # Социальные снимки (отношения, доверие, последний контакт)
            "social_snapshots": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["person", "relation", "trust_level", "last_contact_date", "notes"],
                    "additionalProperties": False,
                    "properties": {
                        # Человек
                        "person": {"type": "string"},
                        # Отношение
                        "relation": {"type": "string"},
                        # Уровень доверия
                        "trust_level": {"type": "number", "minimum": 0, "maximum": 1},
                        # Дата последнего контакта
                        "last_contact_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                        # Примечание
                        "notes": {"type": ["string", "null"]}
                    }
                }
            },

            # Этапы развития навыков (карьерные/учебные)
            "skill_milestones": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["skill", "level", "achieved_on", "evidence", "salience"],
                    "additionalProperties": False,
                    "properties": {
                        # Навык
                        "skill": {"type": "string"},
                        # Уровень
                        "level": {"type": "string"},
                        # Достигнуто на
                        "achieved_on": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                        # Доказательства
                        "evidence": {"type": ["string", "null"]},
                        # Выдача
                        "salience": {"type": "number", "minimum": 0, "maximum": 1}
                    }
                }
            },

            # Подсказки для поиска
            "retrieval_cues": {
                "type": "array",
                "items": {"type": "string"}
            },
        }
    }

    schema = {
        "type": "object",
        "required": ["memory"],
        "additionalProperties": False,
        "properties": {
            "memory": {
                "type": "array",
                "minItems": count,
                "maxItems": count,
                "items": schema_memory
            }
        }
    }

    example = {
        "memory": [{
            "events": {
                "major_events": [
                    {
                        "id": "evt-2020-failed-pitch",
                        "date": "2020-11-10",
                        "title": "Неудачная презентация инвесторам",
                        "description": "Презентация не прошла — недостаточно метрик, получил конструктивную критику.",
                        "importance": 7,
                        "salience": 0.8,
                        "tags": ["startup", "pitch", "learning"],
                        "sensitive": False,
                        "source": "inferred"
                    },
                    {
                        "id": "evt-2023-mini-exit",
                        "date": "2023-06-01",
                        "title": "Продажа небольшого проекта",
                        "description": "Успешно продал side-project на небольшую сумму.",
                        "importance": 6,
                        "salience": 0.6,
                        "tags": ["achievement", "finance"],
                        "sensitive": False,
                        "source": "profile"
                    }
                ]
            },
            "autobiographical_facts": [
                {"fact": "Технический основатель, строит AI-продукты", "since": "2018-01-01", "confidence": 0.95, "source": "core"},
                {"fact": "Предпочитает минимализм в стиле одежды", "since": None, "confidence": 0.8, "source": "behavioral"}
            ],
            "goals_and_tasks": {
                "short_goals": [
                    {"id": "g1", "title": "Сделать MVP", "created_on": "2025-09-01", "due_date": "2025-11-30", "progress": 40, "priority": "high", "notes": "Нужны данные пользователей", "salience": 0.9}
                ],
                "long_goals": [
                    {"id": "G-Company", "title": "Вырастить стартап до выхода на рынок", "target_date": "2027-12-31", "progress": 15, "priority": "high", "notes": None, "salience": 1.0}
                ]
            },
            "conversation_snippets": [
                {"date": "2025-10-01", "interlocutor": "investor_ivan", "snippet": "Нужны метрики по retention", "intent": "ask_metrics", "sentiment": "neutral", "sensitive": False, "tags": ["investor", "metrics"]}
            ],
            "habit_logs": [
                {"habit": "Бег", "frequency": "weekly", "streak_days": 14, "last_performed": "2025-10-31", "notes": "обычно по утрам", "salience": 0.3}
            ],
            "health_incidents": [
                {"date": "2024-05-12", "description": "Разрыв связки (левая нога)", "severity": "medium", "sensitive": True, "follow_up_needed": False}
            ],
            "financial_memories": {
                "major_purchases": [
                    {"date": "2025-09-20", "amount": 290000, "currency": "KZT", "description": "Крупная покупка оборудования", "tags": ["tools"]}
                ],
                "missed_payments": [],
                "last_credit_event": {"date": "2025-09-19", "amount": 290000, "currency": "KZT", "description": "Погашение частично просрочено"}
            },
            "social_snapshots": [
                {"person": "Отец", "relation": "родитель", "trust_level": 0.9, "last_contact_date": "2025-10-25", "notes": "эмоциональная поддержка"}
            ],
            "skill_milestones": [
                {"skill": "Python", "level": "expert", "achieved_on": "2022-07-01", "evidence": "прошло 6 лет практики", "salience": 0.8}
            ],
            "retrieval_cues": ["MVP", "инвесторы", "emergency_fund"]
        }]
    }

    return system_instruction_memory, example, schema
