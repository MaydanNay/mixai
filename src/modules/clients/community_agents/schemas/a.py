count = 30

a = {
    "daily_life": {
        "daily_routine": "Утром пишу код, днём встречи, вечером исследую новые идеи.",
        "work_hours": "09:00-18:00",
        "leisure_activities": [ "кодинг", "спорт", "чтение технических блогов" ],
    },

    "online_presence": {
        "platforms": [ "Telegram", "GitHub", "YouTube" ],
        "activity_description": "Публикует технические мысли и туториалы, участвует в профильных чатах (без личных ссылок)."
    },
    
}

safety_flags = {
    "type": "array",
    "minItems": count,
    "maxItems": count,
    "items": {
        "type": "object",
        "required": [
            "financial", 
            "behavioral", 
        ],
        "properties": {
            "safety_flags": {
                "type": "object",
                "properties": {
                    "allowed_content": {"type": "array", "items": {"type": ["string", "null"]}},
                    "forbidden_topics": {"type": "array", "items": {"type": ["string", "null"]}},
                    # "political_sensitivity": boolean + level (0..1), sensitive.
                    "privacy_sensitivity_flags": {"type": "array", "items": {"type": ["string", "null"]}},

                }
            },
            "validation_issues": {"type": "array", "items": {"type": "string"}},
            "normalized": {"type": "boolean"}
        }
    }
}