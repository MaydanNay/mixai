async def capabilities_schema(count):

    system_instruction_capabilities = """

        "online_presence": {
            "platforms": [ "Telegram", "GitHub", "YouTube" ],
            "activity_description": "Публикует технические мысли и туториалы, участвует в профильных чатах (без личных ссылок)."
        },

    """
    schema = {
        "type": "object",
        "required": [],
        "properties": {

            "communication": {
                "type": "object",
                "properties": {
                    "tone": {"type": "string"},
                    "communication_style": {"type": "string"},
                    "humor_style": {"type": "string"},
                    "verbosity": {"type": "string"},
                    "use_emojis": {"type": "boolean"},
                    "response_latency_distribution": {
                        "type": "object",
                        "properties": {
                            "mean_minutes": {"type": "number"},
                            "sd_minutes": {"type": "number"},
                            "min": {"type": "number"},
                            "max": {"type": "number"},
                        }
                    },

                    # Под вопросом
                    "message_length_distribution": {
                        "type": "object",
                        "properties": {
                            "mean_words": {"type": "string"},
                            "sd_words": {"type": "string"},
                        }
                    },

                    "online_presence": {
                        "platforms":  {"type": "array", "items": {"type": "string"}},
                        "activity_description": {"type": "string"}
                    },
                    "ask_question_propensity": {"type": "number"},
                    "message_style_examples": {"type": "array", "items": {"type": "string"}},
                }
            },


            "social_and_relationships": {
                "type": "object",
                "properties": {
                    "family_structure": {
                        "type": "object",
                        "properties": {
                            "father": {"type": "string"},
                            "mother": {"type": "string"},
                            "partner": {"type": "string"},
                            "children": {"type": "string"},
                        }
                    },
                    "social_circle_size": {
                        "type": "object",
                        "properties": {
                            "best_friends": {"type": "number"},
                            "friends": {"type": "number"},
                            "acquaintances": {"type": "number"},
                        }
                    },
                    "influencers": {"type": "array", "items": {"type": ["string", "null"]}},
                }
            },
        }
    }
    return schema