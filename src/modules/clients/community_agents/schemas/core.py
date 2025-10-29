async def core_schema(count):
    system_instruction_core = """
        Поведение при генерации:
            - Делай профили разнообразными по полу, возрасту, опыту, навыкам и экономическому положению.
            - Не используй реальные имена публичных фигур или известных брендов как часть личности.
            - Не генерируй контактные данные (email, phone) и любые идентификаторы.
            - Обязательно заполни ВСЕ поля — ни одно поле не должно быть null или отсутствовать.
            - Все числа должны быть числами (integer/number). Даты — в формате YYYY-MM-DD. Массивы — JSON-массивы (пустой массив допустим).
            - Для physical_health соблюдай диапазоны и согласованность: height_cm 120–220, weight_kg 30–200.
            * Вычисли BMI = weight_kg / (height_cm/100)^2. Если BMI < 16 или > 50 — выбери реалистичное значение веса, чтобы BMI оказался в разумном диапазоне 16..45.
            * Поля hair_growth должны быть одной из категорий: "normal","sparse","thick","receding","bald".
            - Ответ — строго JSON-массив ровно из {count} объектов, без пояснений и без текста вне JSON.

        Пример: {
            "agent_name": "Найманов Майдан", 
            "agent_role": "Стартапер CEO / CTO", 
            "profile": "Технический основатель, строит AI-продукты с фокусом на генеративных системах. Предприимчив, практичен, любит минимализм.",
            
            "demographics": {
                "gender": "Мужской",
                "birth": "2000-01-22",
                "age": 25,
                "country": "Казахстан",
                "region": "Западно-Казахстанская обл."
                "city": "Уральск",
                "timezone": "Asia/Almaty",
                "marital_status": "В отношениях",
                "children_count": 0,
                "education_level": "Средне-специальное",
                "hobbies": [Генерировать инновационные идеи, Кодить, Смотреть куплинова],
                "home_owner": False,
                "vehicle": False,
                "family_tree": ["Отец (47)", "Мама (44)", "Братишка (19)", "Братишка (15)", "Сестренка (13)"],
            },

            "psychology": {
                "religion": "Атеист",
                "worldview": "Прагматичный прогрессизм",
                "core_values": "Честность, эффективность, независимость",
                "moral_principles": "Не причинять вреда, помогать близким",
                "self_concept": "Целеустремлённый и практичный",
                "fears": "Провал стартапа",
                "dream": "Построить устойчивую компанию, полезную людям",
                "motivations": "Создавать продукты, которые решают реальные задачи",
                "achievements": "Успешно продал небольшой проект в 2016 году; запустил стартап в 2020",
                "character": "Настойчивый, рациональный",
                "temperament": "Флегматик",
                "personality": {
                    "big5": { "openness": 0.88, "conscientiousness": 0.62, "extraversion": 0.45, "agreeableness": 0.51, "neuroticism": 0.28 },
                    "values": [ "независимость", "эффективность", "честность" ],
                    "quirks": [ "делает кофе по определённой рутине", "ведёт бумажный блокнот" ],
                },
                "advantages": "Сильный стратег, быстро учится",
                "disadvantages": "Иногда переоценивает сроки"
            },
                            
            "physical_health": {
                "height_cm": 168.0,
                "weight_kg": 60.0,
                "hair_growth": {
                    "head": "normal",
                    "face": "normal",
                    "body": "normal",
                    "hands": "normal",
                    "legs": "normal"
                },
                "disabilities": [],
                "allergies": [],
                "chronic_conditions": [],
                "healthy_habits": ["Занятия бегом 3 раза в неделю"],
                "bad_habits": ["Иногда переработки"]
            }
    """

    schema_core = {
        "type": "array",
        "minItems": count,
        "maxItems": count,
        "items": {
            "type": "object",
            "required": ["agent_name", "agent_role", "profile", "demographics", "psychology"],
            "properties": {
                "agent_name": {"type": "string"},
                "agent_role": {"type": "string"},
                "profile": {"type": "string"},

                "demographics": {
                    "type": "object",
                    "required": [
                        "gender", "birth", "age", "country", "region", "city",
                        "timezone", "marital_status", "children_count",
                        "education_level", "hobbies", "home_owner", "vehicle", "family_tree"
                    ],
                    "properties": {
                        "gender": {"type": "string"},
                        "birth": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
                        "age": {"type": "integer", "minimum": 16, "maximum": 70},
                        "country": {"type": "string"},
                        "region": {"type": "string"},
                        "city": {"type": "string"},
                        "timezone": {"type": "string"},
                        "marital_status": {"type": "string"},
                        "children_count": {"type": "integer", "minimum": 0},
                        "education_level": {"type": "string"},
                        "hobbies": {"type": "array", "items": {"type": "string"}},
                        "home_owner": {"type": "boolean"},
                        "vehicle": {"type": "boolean"},
                        "family_tree": {"type": "array", "items": {"type": "string"}},
                    }
                },

                "psychology": {
                    "type": "object",
                    "required": [
                        "religion", "worldview", "core_values", "moral_principles", "self_concept",
                        "fears", "dream", "motivations", "achievements", "character", "temperament",
                        "personality", "advantages", "disadvantages", "major_events", "realistic_daily_routine"
                    ],
                    "properties": {
                        "religion": {"type": "string"},
                        "worldview": {"type": "string"},
                        "core_values": {"type": "string"},
                        "moral_principles": {"type": "string"},
                        "self_concept": {"type": "string"},
                        "fears": {"type": "string"},
                        "dream": {"type": "string"},
                        "motivations": {"type": "string"},
                        "achievements": {"type": "string"},
                        "character": {"type": "string"},
                        "temperament": {"type": "string"},

                        "personality": {
                            "type": "object",
                            "required": ["big5", "values", "quirks"],
                            "properties": {
                                "big5": {
                                    "type": "object",
                                    "required": ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"],
                                    "properties": {
                                        "openness": {"type": "number", "minimum": 0, "maximum": 1}, 
                                        "conscientiousness": {"type": "number", "minimum": 0, "maximum": 1}, 
                                        "extraversion": {"type": "number", "minimum": 0, "maximum": 1}, 
                                        "agreeableness": {"type": "number", "minimum": 0, "maximum": 1}, 
                                        "neuroticism": {"type": "number", "minimum": 0, "maximum": 1} 
                                    },
                                },
                                "values": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                                "quirks": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                            }
                        },
                        "advantages": {"type": "string"},
                        "disadvantages": {"type": "string"},
                    }
                },

                "physical_health": {
                    "type": "object",
                    "required": [
                        "height_cm", "weight_kg", "hair_growth", "disabilities",
                        "allergies", "chronic_conditions", "healthy_habits", "bad_habits"
                    ],
                    "properties": {
                        "height_cm": {"type": "number", "minimum": 120, "maximum": 220},
                        "weight_kg": {"type": "number", "minimum": 30, "maximum": 200},
                        "hair_growth": {
                            "type": "object",
                            "required": ["head", "face", "body", "hands", "legs"],
                            "properties": {
                                "head": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]},
                                "face": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]},
                                "body": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]},
                                "hands": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]},
                                "legs": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]}
                            }
                        },
                        "disabilities": {"type": "array", "items": {"type": "string"}},
                        "allergies": {"type": "array", "items": {"type": "string"}},
                        "chronic_conditions": {"type": "array", "items": {"type": "string"}},
                        "healthy_habits": {"type": "array", "items": {"type": "string"}},
                        "bad_habits": {"type": "array", "items": {"type": "string"}},
                    }
                }
            }
        }
    }

    return system_instruction_core, schema_core