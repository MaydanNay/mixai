# src/modules/clients/community_agents/schemas/behavioral.py

import json

async def get_behavioral_schema(count, profile):
    """Построение поведенческой схемы для AI-человека"""
    type = "behavioral"
    system_instruction_core = f"""
        Ты — генератор подробных поведенческих способностей агента.
        Вход: JSON-объект profile (полный профиль агента), который нужно проанализировать.
        Задача: на основе profile сгенерировать ТОЛЬКО JSON-объект(ы) соответствующие схеме {type}. 
        Возвращай ровно {count} объектов внутри поля \"{type}\" — т.е. объект {{ \"{type}\": [...] }}.

        Правила:
        - Числовые значения в пределах указанных диапазонов.
        - Используй страну/пол/возраст и другие данные из profile для приоритета генерации {type}.
        - Поддерживай согласованность данных
        - Если не хватает информации, делай реалистичные предположения и помечай их в поле `inference_notes`.

        profile:\n {json.dumps(profile, ensure_ascii=False)}
    """

    schema_behavioral = {
        "type": "object",
        "required": ["behavioral", "preferred_channels", "daily_life", "relationships", "preferences_and_tastes",],
        "additionalProperties": False,
        "properties": {
            # Поведение
            "behavioral": {
                "type": "object",
                "required": [
                    "typical_response_style", "engagement_times", "response_latency_seconds_median", 
                    "engagement_rate", "drivers_of_decision", "external_factors", "persuasion_triggers", 
                    "ongoing_needs", "decision_time_days",
                    "brand_loyalty", "trust_level", "tech_savviness", "responsiveness", "peak_contact_hours" 
                ],
                "additionalProperties": False,
                "properties": {
                    # Типичный стиль ответа
                    "typical_response_style": {"type": "string", "enum": ["concise", "detailed", "questioning", "directive", "empathic"]},
                    
                    # Время взаимодействия 
                    "engagement_times": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": ["from", "to"],
                            "additionalProperties": False,
                            "properties": {
                                # От
                                "from": {"type": "string", "pattern": "^([01]\\d|2[0-3]):([0-5]\\d)$"},
                                # До
                                "to": {"type": "string", "pattern": "^([01]\\d|2[0-3]):([0-5]\\d)$"}
                            }
                        }
                    },

                    # Медиана задержки ответа в секундах
                    "response_latency_seconds_median": {"type": "integer", "minimum": 0},
                    
                    # Коэффициент вовлеченности
                    "engagement_rate": {"type": "number", "minimum": 0, "maximum": 1},

                    # Факторы влияющие на принятие решений
                    "drivers_of_decision": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    
                    # Внешние факторы
                    "external_factors": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    
                    # Триггеры убеждения
                    "persuasion_triggers": {"type": "array", "minItems": 1, "items": {"type": "string"}},

                    # Постоянные потребности
                    "ongoing_needs": {"type": "string"},

                    # Время принятия решения в днях
                    "decision_time_days":{"type": "integer","minimum": 0},
                    
                    # Лояльность к бренду
                    "brand_loyalty": {"type": "string", "enum": ["none", "low", "medium", "high", "very_high"]},
                    
                    # Уровень доверия
                    "trust_level": {"type": "number", "minimum": 0, "maximum": 100},
                    
                    # Техническая подкованность
                    "tech_savviness": {"type": "string", "enum": ["novice", "intermediate", "advanced", "power_user"]},
                    
                    # Отзывчивость
                    "responsiveness": {"type": "string", "enum": ["slow", "normal", "fast"]},
                    
                    # Пиковые часы контакта
                    "peak_contact_hours": {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 23},"minItems": 1}
                }
            },

            # Предпочтительные каналы
            "preferred_channels": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["channel", "weight"],
                    "additionalProperties": False,
                    "properties": {
                        "channel": {"type": "string"}, 
                        "weight": {"type": "number", "minimum": 0, "maximum": 1}
                    }
                }
            },

            # Повседневная жизнь
            "daily_life": {
                "type": "object",
                "required": ["daily_routine", "leisure_activities"],
                "additionalProperties": False,
                "properties": {
                    "daily_routine": {"type": "string"},
                    "leisure_activities": {"type": "array", "items": {"type": "string"}, "minItems": 1}
                },
            },

            # Отношения
            "relationships": {
                "type": "object",
                "required": ["to_money", "to_children", "to_animals", "to_nature"],
                "additionalProperties": False,
                "properties": {
                    # К деньгам
                    "to_money": {"type": "string"},
                    # К детям
                    "to_children": {"type": "string"},
                    # К животным
                    "to_animals": {"type": "string"},
                    # К природе
                    "to_nature": {"type": "string"},
                }
            },

            # Предпочтения и вкусы
            "preferences_and_tastes": {
                "type": "object",
                "required": [
                    "clothing_style", "favorite_topics", "disliked_topics", "favorite_number", "disliked_number",
                    "favorite_color", "disliked_color", "favorite_brands", "disliked_brands", "favorite_foods", "disliked_foods", "favorite_media"
                ],
                "additionalProperties": False,
                "properties": {
                    # Стиль одежды
                    "clothing_style": {"type": "string"},

                    # Любимые и нелюбимые темы
                    "favorite_topics": {"type": "array", "items": {"type": "string"}},
                    "disliked_topics": {"type": "array", "items": {"type": "string"}},

                    # Любимые и нелюбимые числа
                    "favorite_number": {"type": "array", "items": {"type": ["integer", "null"]}},
                    "disliked_number": {"type": "array", "items": {"type": ["integer", "null"]}},

                    # Любимые и нелюбимые цвета
                    "favorite_color": {"type": "array", "items": {"type": ["string", "null"]}},
                    "disliked_color": {"type": "array", "items": {"type": ["string", "null"]}},

                    # Любимые и нелюбимые бренды
                    "favorite_brands": {"type": "array", "items": {"type": ["string", "null"]}},
                    "disliked_brands": {"type": "array", "items": {"type": ["string", "null"]}},

                    # Любимая и нелюбимая еда
                    "favorite_foods": {"type": "array", "items": {"type": ["string", "null"]}},
                    "disliked_foods": {"type": "array", "items": {"type": ["string", "null"]}},
                    
                    # Любимые медиа
                    "favorite_media": {
                        "type": "object",
                        "required": ["movies", "series", "anime", "books", "games"],
                        "additionalProperties": False,
                        "properties": {
                            # Фильмы
                            "movies": {"type": "array", "items": {"type": ["string", "null"]}},
                            # Сериалы
                            "series": {"type": "array", "items": {"type": ["string", "null"]}},
                            # Аниме
                            "anime": {"type": "array", "items": {"type": ["string", "null"]}},
                            # Книги
                            "books": {"type": "array", "items": {"type": ["string", "null"]}},
                            # Игры
                            "games": {"type": "array", "items": {"type": ["string", "null"]}},
                        }
                    },
                }
            },
        }
    }

    schema = {
        "type": "object",
        "required": ["behavioral"],
        "additionalProperties": False,
        "properties": {
            "behavioral": {
                "type": "array",
                "minItems": count,
                "maxItems": count,
                "items": schema_behavioral
            }
        }
    }

    example = {
        "behavioral": [{
            "behavioral": {
                "typical_response_style": "concise",
                "engagement_times": [
                    {"from": "09:00", "to": "12:00"},
                    {"from": "19:00", "to": "22:30"}
                ],
                "response_latency_seconds_median": 300,
                "engagement_rate": 0.65,
                "drivers_of_decision": [
                    "эффективность",
                    "скорость внедрения",
                    "стоимость",
                    "масштабируемость",
                    "репутация поставщика"
                ],
                "external_factors": [
                    "финансирование стартапа",
                    "нагрузка команды",
                    "рыночная конъюнктура"
                ],
                "persuasion_triggers": [
                    "короткие кейсы и результаты (ROI)",
                    "конкретные технические детали",
                    "сравнения по времени внедрения",
                    "реальные примеры успешного использования"
                ],
                "ongoing_needs": "быстрая валидация идей, техническая обратная связь, доступ к инструментам и ресурсам для прототипирования",
                "decision_time_days": 7,
                "brand_loyalty": "medium",
                "trust_level": 70,
                "tech_savviness": "power_user",
                "responsiveness": "fast",
                "peak_contact_hours": [10, 11, 15]
            },
            "preferred_channels": [
                {"channel": "Telegram", "weight": 0.40},
                {"channel": "Email", "weight": 0.30},
                {"channel": "LinkedIn", "weight": 0.20},
                {"channel": "Phone", "weight": 0.10}
            ],
            "daily_life": {
                "daily_routine": "Утро — проверка почты и код, день — встречи/архитектура, вечер — эксперименты и чтение/видео по продукту",
                "leisure_activities": [
                    "генерация идей",
                    "программирование",
                    "просмотр технических и развлекательных видео (YouTube)"
                ]
            },
            "relationships": {
                "to_money": "инструмент для достижения целей и масштабирования проектов",
                "to_children": "не имеет детей — нейтральное/позитивное отношение к детям",
                "to_animals": "положительное, любит домашних животных",
                "to_nature": "ценит отдых на природе как способ перезагрузки"
            },
            "preferences_and_tastes": {
                "clothing_style": "минимализм, casual — удобство и простота",
                "favorite_topics": ["генеративный AI", "продуктовый менеджмент", "стартап-культура"],
                "disliked_topics": ["мелкая бюрократия", "пустые совещания", "политические дискуссии"],
                "favorite_number": [7],
                "disliked_number": [13],
                "favorite_color": ["черный", "тёмно-синий"],
                "disliked_color": ["ярко-розовый"],
                "favorite_brands": ["Apple", "JetBrains", "AWS"],
                "disliked_brands": ["Oracle"],
                "favorite_foods": ["плов", "суши"],
                "disliked_foods": ["фастфуд"],
                "favorite_media": {
                    "movies": ["Inception", "The Social Network"],
                    "series": ["Silicon Valley"],
                    "anime": [],
                    "books": ["Zero to One", "Lean Startup"],
                    "games": ["Factorio"]
                }
            }
        }]
    }

    return system_instruction_core, example, schema