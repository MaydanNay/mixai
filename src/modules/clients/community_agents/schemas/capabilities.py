async def get_capabilities_schema(count):

    system_instruction_capabilities = f"""
        Ты — генератор подробных технических и поведенческих способностей виртуального агента.
        Вход: JSON-объект core_profile (полный профиль агента), который нужно проанализировать.
        Задача: на основе core_profile сгенерировать ТОЛЬКО JSON-объект(ы) соответствующие схеме capabilities_schema.
        Возвращай ровно {count} объектов в виде JSON-массива. Никакого текста вне JSON.

        Правила:
        - Не генерируй реальные контактные данные или идентификаторы.
        - Заполняй все обязательные поля. Никаких null/отсутствующих обязательных полей.
        - Числовые значения в пределах указанных диапазонов (intelligence.score 0..100, years >= 0).
        - Используй уровни: novice|intermediate|advanced|expert.
        - Языки: минимум 1; proficiency одно из: native, fluent, professional, intermediate, basic.
        - allowed_tools и tool_permissions должны быть реалистичными для профессии/образования агента.
        - embedding_vector допустимо пустым массивом.
        - Используй страну/язык/опыт из core_profile для приоритета доменов и навыков.
        - Поддерживай согласованность: больше лет опыта -> более высокий уровень.
        - Если не хватает информации, делай реалистичные предположения и помечай их в поле `inference_notes`.

        Пример одного объекта: {{
            "capabilities": {{
                "intelligence": {{
                    "score": 78, 
                    "category": 
                    "above_average", 
                    "profile": ["analytical", "creative"]
                }},
                "expertise": ["machine learning", "product management"],
                "languages": [{{
                    "language":"Russian",
                    "proficiency":"native"
                }}],
                "skills": [{{
                    "name": "Python",
                    "category": "programming",
                    "level": "expert",
                    "years": 6
                }}],
                "hard_skills": ["python", "sql", "pytorch"],
                "soft_skills": ["communication", "problem solving"],
                "certifications":[{{
                    "name": "AWS Solutions Architect", 
                    "issuer": "AWS",
                    "year": 2022
                }}],
                "domains": ["saas", "ml"],
                "allowed_tools": ["notebook", "web-browser", "api-client"],
                "tool_permissions": {{
                    "notebook": "execute", 
                    "api-client": "write"
                }},
                "endorsements": 12,
                "skill_score": 85.5,
                "availability": {{
                    "work_hours": "09:00-18:00",
                    "peak_hours": [10, 11, 15]
                }},
                "embedding_vector": [],
                "inference_notes": "inferred expertise from profile education and work history"
            }},
            
            "employment": {{ 
                "current_occupation": "CTO", 
                "occupation_industry": "software", 
                "income_range": "3000-5000", 
                "occupation_history": [] 
            }},

            "typical_active_hours": {{ 
                "daily_routine": "working mornings", 
                "weekend_behavior": "learning", 
                "vacation_patterns": {{
                    "frequency": "1-2/year",
                    "preferred_destination":"beach"
                }} 
            }},
        }}
    """
    
    capabilities_schema = {
        "type": "object",
        "required": ["capabilities", "employment", "typical_active_hours"],
        "additionalProperties": False,
        "properties": {
            "capabilities": {
                "type": "object",
                "required": [
                    "intelligence", "skills", "hard_skills", "soft_skills",
                    "certifications", "domains", "allowed_tools"
                ],
                "additionalProperties": False,
                "properties": {
                    "intelligence": {
                        "type": "object",
                        "required": ["score", "category"],
                        "additionalProperties": False,
                        "properties": {
                            "score": {"type": "number", "minimum": 0, "maximum": 100},
                            "category": {"type": "string", "enum": ["very_low", "low", "below_average", "average", "above_average", "high", "very_high"]},
                            "profile": {"type": "array", "items": {"type": "string"}}
                        }
                    },

                    "expertise": {"type": "array", "items": {"type": "string"}},

                    "languages": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": ["language", "proficiency"],
                            "additionalProperties": False,
                            "properties": {
                                "language": {"type": "string"},
                                "proficiency": {"type": "string", "enum": ["native", "fluent", "professional", "intermediate", "basic"]}
                            }
                        },
                    },

                    "skills": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["name", "category", "level", "years"],
                            "additionalProperties": False,
                            "properties": {
                                "name": {"type": "string"},
                                "category": {"type": "string"},
                                "level": {"type": "string", "enum": ["novice", "intermediate", "advanced", "expert"]},
                                "years": {"type": "integer", "minimum": 0}
                            }
                        }
                    },

                    "hard_skills": {"type": "array", "items": {"type": "string"}},
                    "soft_skills": {"type": "array", "items": {"type": "string"}},

                    "certifications": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "issuer": {"type": ["string", "null"]},
                                "year": {"type": ["integer", "null"], "minimum": 1960}
                            }
                        }
                    },

                    "domains": {"type": "array", "items": {"type": "string"}},
                    "allowed_tools": {"type": "array", "items": {"type": "string"}},

                    "tool_permissions": {
                        "type": "object",
                        "additionalProperties": {"type": "string", "enum": ["none", "read", "write", "execute"]}
                    },
                    
                    "endorsements": {"type": "integer", "minimum": 0},
                    "skill_score": {"type": "number"},

                    "availability": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "work_hours": {"type": "string", "pattern": "^\\d{2}:\\d{2}-\\d{2}:\\d{2}$"},
                            "peak_hours": {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 23}}
                        }
                    },

                    "embedding_vector": {"type": "array", "items": {"type": "number"}},
                    "inference_notes": {"type": "string"}
                }
            },

            "employment": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "current_occupation": {"type": ["string", "null"]},
                    "occupation_industry": {"type": ["string", "null"]},
                    "income_range": {"type": ["string", "null"]},
                    "occupation_history": {
                        "type": "array", 
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "from": {"type": "integer"},
                                "to": {"type": ["integer", "null"]},
                                "title": {"type": "string"},
                                "employer": {"type": ["string", "null"]}
                            }
                        }
                    }
                }
            },
            
            "typical_active_hours": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "daily_routine": {"type": "string"},
                    "weekend_behavior": {"type": "string"},
                    "vacation_patterns": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "frequency": {"type": "string"},
                            "preferred_destination": {"type": "string"},
                        }
                    }
                }
            },
        }
    }

    # верхнеуровневая схема: массив ровно count элементов
    top_level_schema = {
        "type": "array",
        "minItems": count,
        "maxItems": count,
        "items": capabilities_schema
    }

    return system_instruction_capabilities, top_level_schema