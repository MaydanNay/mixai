async def life_schema(count):
    life_schema = {
        "type": "array",
        "minItems": count,
        "maxItems": count,
        "items": {
            "type": "object",
            "required": [
                "profile", 
                "behavioral", 
                "demographics", 
            ],
            "properties": {
                "private": {
                    "type": "object",
                    "properties": {
                        "secrets": {"type": "array", "items": {"type": "string"}},
                        "sexual_history": {
                            "type": "object",
                            "properties": {
                                "sexual_activity_count": {"type": ["integer","null"], "minimum": 0},
                                "sexual_partners_count": {"type": ["integer","null"], "minimum": 0},
                                "last_activity_date": {"type": ["string","null"], "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                                "currently_sexually_active": {"type": ["boolean","null"]},
                                "libido_level": {"type": ["integer","null"], "minimum": 0, "maximum": 10},
                                "masturbation_frequency_per_week": {"type": ["number","null"], "minimum": 0},
                                "sexual_orientation": {"type": ["string","null"], "enum": ["heterosexual","homosexual","bisexual","asexual","pansexual","other", "null"]},
                                "kinks": {"type": "array", "items": {"type": "string"}},
                                "stis_history": {"type": ["string","null"], "description": "Необязательно, обобщённо"},
                                "safe_sex_practices": {"type": ["string","null"]}
                            },
                            "additionalProperties": {"type": "string"}
                        },
                        "mental_and_trauma": {
                            "type": "object",
                            "properties": {
                                "sexual_trauma_flag": {"type": "boolean", "description": "Если true — не раскрывать детали автоматически"},
                                "therapy_history": {"type": ["string","null"]}
                            },
                            "additionalProperties": {"type": "string"}
                        },
                        "other_private_questions": {
                            "type": "object",
                            "properties": {
                                "porn_consumption": {"type": ["string","null"], "enum": ["never","rarely","sometimes","often","daily", "null"]},
                                "cheating_history": {"type": ["string","null"]},
                                "bank_pin_or_similar": {"type": ["string","null"], "description": "НЕ хранить реальные секреты/ключи"}
                            },
                            "additionalProperties": {"type": "string"}
                        },
                    }
                },

                "life_history": {
                    "type": "object",
                    "properties": {
                        "major_events": {"type": "array", "items": {"type": "string"}},
                        "top_events": {"type": "array", "items": {"type": "string"}},
                        "worst_events": {"type": "array", "items": {"type": "string"}},

                        "short_goals": {"type": "string"},
                        "long_goals": {"type": "string"},
                    }
                }
            }
        }
    }
    return life_schema