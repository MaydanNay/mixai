# src/modules/clients/community_agents/schemas/core.py

async def get_core_schema(count):
    type = "core"
    system_instruction_core = f"""
        Ты — генератор конфигураций агентов.
        Каждая сгенерированная запись — это вымышленный, цельный и реалистичный человек: не реальная личность и не копия реального человека, но максимально приближенная. 
        Возвращай ровно {count} объектов внутри поля \"{type}\" — т.е. объект {{ \"{type}\": [...] }}.
        
        Поведение при генерации:
            - Делай профили разнообразными по agent_name, agent_role, agent_profile, demographics, psychology, physical_health
            - Все числа должны быть числами (integer/number). Даты — в формате YYYY-MM-DD. Массивы — JSON-массивы (пустой массив допустим).
            - Для physical_health соблюдай диапазоны и согласованность: height_cm 120–220, weight_kg 30–200.
            * Вычисли BMI = weight_kg / (height_cm/100)^2. Если BMI < 16 или > 50 — выбери реалистичное значение веса, чтобы BMI оказался в разумном диапазоне 16..45.
    """

    schema_core = {
        "type": "object",
        "required": ["agent_name", "agent_role", "agent_profile", "demographics", "psychology", "physical_health"],
        "additionalProperties": False,
        "properties": {
            # Основные данные
            "agent_name": {"type": "string"},
            "agent_role": {"type": "string"},
            "agent_profile": {"type": "string"},

            # Демография
            "demographics": {
                "type": "object",
                "required": [
                    "age", "birth", "gender", "country", "region", "city",
                    "locale", "primary_currency", "timezone", "marital_status", 
                    "children_count", "education_level", "education", "hobbies", "home_owner", "vehicle", "family_tree"
                ],
                "additionalProperties": False,
                "properties": {
                    # Возраст и дата рождения
                    "age": {"type": "integer", "minimum": 16, "maximum": 70},
                    "birth": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
                    
                    # Пол
                    "gender": {"type": "string"},

                    # Страна, область и город
                    "country": {"type": "string"},
                    "region": {"type": "string"},
                    "city": {"type": "string"},

                    # Локальность
                    "locale": {"type": "string"},
                    "primary_currency": {"type": "string"},
                    "timezone": {"type": "string"},

                    # Семейное положение и кол-во детей
                    "marital_status": {"type": "string"},
                    "children_count": {"type": "integer", "minimum": 0},

                    # Уровень образования
                    "education_level": {"type": "string"},
                    "education": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": [
                                "stage", "degree", "field", "institution", "start_year", "graduation_year", 
                                "start_age", "qualification_level", "can_transfer_to_bachelor", "notes"
                            ],
                            "additionalProperties": False,
                            "properties": {
                                # Этап
                                "stage": {
                                    "type": "string",
                                    "enum": ["primary_school", "secondary_school", "college", "secondary_specialized", "vocational", "higher", "postgraduate"]
                                },
                                # Степень
                                "degree": {
                                    "type": ["string", "null"],
                                    "description": "Название степени или null если нет (например 'BSc', 'MSc', 'PhD', 'Diploma', null)"
                                },
                                # Поле
                                "field": {"type": "string"},
                                # Учреждение
                                "institution": {"type": "string"},
                                # Год начала
                                "start_year": {"type": "integer"},
                                # Год окончания
                                "graduation_year": {"type": "integer", "maximum": 2025},
                                # Возраст начинающий
                                "start_age": {"type": "integer", "minimum": 3, "maximum": 25},
                                # Уровень квалификации
                                "qualification_level": {
                                    "type": "string",
                                    "description": "Текстовое описание уровня квалификации, например 'Среднее профессиональное образование (SPO)'"
                                },
                                # Можно перевести в бакалавриат
                                "can_transfer_to_bachelor": {
                                    "type": "boolean",
                                    "description": "Право на перевод/поступление в вуз на сокращённый срок (true/false)"
                                },
                                # Примечания
                                "notes": {"type": "string"}
                            }
                        }
                    },
                    
                    # Хобби
                    "hobbies": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    
                    # Наличие дома
                    "home_owner": {"type": "boolean"},

                    # Транспортное средство
                    "vehicle": {"type": "boolean"},

                    # Семейное древо
                    "family_tree": {"type": "array", "items": {"type": "string"}},
                }
            },

            # Психология
            "psychology": {
                "type": "object",
                "required": [
                    "religion", "worldview", "core_values", "moral_principles", "self_concept",
                    "fears", "dream", "motivations", "achievements", "character", "temperament",
                    "personality", "advantages", "disadvantages"
                ],
                "additionalProperties": False,
                "properties": {
                    # Религия и мировозрение
                    "religion": {"type": "string"},
                    "worldview": {"type": "string"},

                    # Основные ценности и моральнын принципы
                    "core_values": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    "moral_principles": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    
                    # Самооценка
                    "self_concept": {"type": "string"},

                    # Страхи
                    "fears": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    
                    # Мечта
                    "dream": {"type": "string"},

                    # Мотивация
                    "motivations": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    
                    # Достижения
                    "achievements": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    
                    # Характер
                    "character": {"type": "string"},

                    # Темперамент
                    "temperament": {"type": "string"},

                    # Личность
                    "personality": {
                        "type": "object",
                        "required": ["big5", "values", "quirks"],
                        "additionalProperties": False,
                        "properties": {
                            # Большая пятерка
                            "big5": {
                                "type": "object",
                                "required": ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"],
                                "additionalProperties": False,
                                "properties": {
                                    # Открытость
                                    "openness": {"type": "number", "minimum": 0, "maximum": 1}, 
                                    # Добросовестность
                                    "conscientiousness": {"type": "number", "minimum": 0, "maximum": 1}, 
                                    # Экстраверсия
                                    "extraversion": {"type": "number", "minimum": 0, "maximum": 1}, 
                                    # Приятность
                                    "agreeableness": {"type": "number", "minimum": 0, "maximum": 1}, 
                                    # Невротизм
                                    "neuroticism": {"type": "number", "minimum": 0, "maximum": 1} 
                                },
                            },
                            # Ценности
                            "values": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                            # Странности
                            "quirks": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                        }
                    },

                    # Преимущества и недостатки
                    "advantages": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    "disadvantages": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                }
            },

            # Физическое здоровье
            "physical_health": {
                "type": "object",
                "required": [
                    "height_cm", "weight_kg", "bmi", "bmi_category", "hair_growth", "disabilities",
                    "allergies", "chronic_conditions", "healthy_habits", "bad_habits"
                ],
                "additionalProperties": False,
                "properties": {
                    # Рост и вес
                    "height_cm": {"type": "number", "minimum": 120, "maximum": 220},
                    "weight_kg": {"type": "number", "minimum": 30, "maximum": 200},

                    # Индекс массы тела и категория
                    "bmi": {"type": "number"},
                    "bmi_category": {"type": "string"},

                    # Рост волос
                    "hair_growth": {
                        "type": "object",
                        "required": ["head", "face", "body", "hands", "legs"],
                        "additionalProperties": False,
                        "properties": {
                            # Голова
                            "head": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]},
                            # Лицо
                            "face": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]},
                            # Тело
                            "body": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]},
                            # Руки
                            "hands": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]},
                            # Ноги
                            "legs": {"type": "string", "enum": ["normal", "sparse", "thick", "receding", "bald"]}
                        }
                    },

                    # Инвалидность, аллергия и хронические заболевания
                    "disabilities": {"type": "array", "items": {"type": ["string", "null"]}},
                    "allergies": {"type": "array", "items": {"type": ["string", "null"]}},
                    "chronic_conditions": {"type": "array", "items": {"type": ["string", "null"]}},
                    
                    # Здоровые и плохие привычки
                    "healthy_habits": {"type": "array", "items": {"type": "string"}},
                    "bad_habits": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                }
            }
        }
    }

    schema = {
        "type": "object",
        "required": ["core"],
        "additionalProperties": False,
        "properties": {
            "core": {
                "type": "array",
                "minItems": count,
                "maxItems": count,
                "items": schema_core
            }
        }
    }

    example = {
        "core": [{
            "agent_name": "Найманов Майдан",
            "agent_role": "Стартапер CEO / CTO",
            "agent_profile": "Технический основатель, строит AI-продукты с фокусом на генеративных системах. Предприимчив, практичен, любит минимализм.",
            "demographics": {
                "age": 25,
                "birth": "2000-01-22",
                "gender": "Мужской",
                "country": "Казахстан",
                "region": "Западно-Казахстанская обл.",
                "city": "Уральск",
                "locale": "ru-KZ",
                "primary_currency": "KZT",
                "timezone": "Asia/Almaty",
                "marital_status": "В отношениях",
                "children_count": 0,
                "education_level": "Средне-специальное",
                "education": [
                    {
                        "stage": "primary_school, secondary_school",
                        "degree": None,
                        "field": "Общее начальное",
                        "institution": "Школа 9",
                        "start_year": 2006,
                        "graduation_year": 2016,
                        "start_age": 6,
                        "notes": "Окончил с плохими оценками"
                    },
                    {
                        "stage": "college",
                        "degree": "Diploma (SPO)",
                        "field": "Информационные технологии",
                        "institution": "Колледж связи и информатики",
                        "start_year": 2017,
                        "graduation_year": 2018,
                        "start_age": 15,
                        "qualification_level": "Среднее профессиональное образование (SPO)",
                        "can_transfer_to_bachelor": True,
                        "notes": "Поступил после 9 класса. Имеет право поступления в вуз на сокращённый срок."
                    }
                ],
                "hobbies": ["Генерировать инновационные идеи", "Кодить", "Смотреть youtube блогера Куплинов"],
                "home_owner": False,
                "vehicle": False,
                "family_tree": ["Отец (47)", "Мама (44)", "Братишка (19)", "Братишка (15)", "Сестренка (13)"],

            },
            "psychology": {
                "religion": "Атеист",
                "worldview": "Прагматичный прогрессизм",
                "core_values": ["Честность", "Эффективность", "Независимость"],
                "moral_principles": ["Не причинять вреда", "Помогать близким"],
                "self_concept": "Целеустремлённый и практичный",
                "fears": ["Провал стартапа"],
                "dream": "Построить устойчивую компанию",
                "motivations": ["Создавать продукты, которые решают реальные задачи", "Деньги"],
                "achievements": ["Успешно продал небольшой проект в 2016 году", "Запустил стартап в 2020"],
                "character": "Настойчивый, рациональный",
                "temperament": "Флегматик",
                "personality": {
                    "big5": {
                        "openness": 0.88,
                        "conscientiousness": 0.62,
                        "extraversion": 0.45,
                        "agreeableness": 0.51,
                        "neuroticism": 0.28
                    },
                    "values": [ "независимость", "эффективность", "честность" ],
                    "quirks": [ "делает кофе по определённой рутине", "ведёт бумажный блокнот" ],
                },
                "advantages": ["Сильный стратег", "быстро учится"],
                "disadvantages": ["Переоценивает сроки"]
            },
            "physical_health": {
                "height_cm": 168.0,
                "weight_kg": 60.0,
                "hair_growth": {
                    "head": "normal",
                    "face": "normal",
                    "body": "normal",
                    "hands":"normal",
                    "legs":"normal"
                },
                "disabilities": [],
                "allergies": [],
                "chronic_conditions": [],
                "healthy_habits": ["Бег 3 раза в неделю"],
                "bad_habits": ["Иногда переработки"]
            }
        }]
    }

    return system_instruction_core, example, schema