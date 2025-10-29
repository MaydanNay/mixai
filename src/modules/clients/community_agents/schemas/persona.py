async def persona_schema(count):

    system_instruction_example = """
        "employment": {
            "current_occupation": "Founder / CTO",
            "occupation_industry": "AI / Software",
            "occupation_history": [
                { "from": 2018, "to": 2019, "title": "Руководитель фермы", "employer": "Семейное предприятие" },
                { "from": 2019, "to": 2021, "title": "Серийный предприниматель", "employer": null },
                { "from": 2021, "to": 2022, "title": "Founder/CEO MixSheeps", "employer": "MixSheeps" },
                { "from": 2023, "to": 2025, "title": "Founder/CEO IT-аутсорс", "employer": "Self-run" },
                { "from": 2025, "to": "present", "title": "Founder/CTO MixAI", "employer": "MixAI" }
            ]
        },

        "personality": {
            "big5": { "openness": 0.88, "conscientiousness": 0.62, "extraversion": 0.45, "agreeableness": 0.51, "neuroticism": 0.28 },
            "values": [ "независимость", "эффективность", "честность" ],
            "quirks": [ "делает кофе по определённой рутине", "ведёт бумажный блокнот" ],
            "major_events": [ { "title": "Первый успешный продукт", "year": 2021, "description": "MVP вышел и принес первые продажи" } ]
        },

        "skills": [
            { "name": "Python", "level": "expert", "years": 6 },
            { "name": "System design", "level": "advanced", "years": 4 },
            { "name": "Product management", "level": "intermediate", "years": 3 }
        ],

        "languages": [
            { "language": "Русский", "proficiency": "native" },
            { "language": "Английский", "proficiency": "fluent" }
        ],

    """
    persona_schema = {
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
                "employment": {
                    "type": "object",
                    "properties": {
                        "current_occupation": {"type": ["string", "null"]},
                        "occupation_industry": {"type": ["string", "null"]},
                        "occupation_history": {
                            "type": "array", 
                            "items": {
                                "type": "object",
                                "properties": {
                                    "from": {"type": "number"},
                                    "to": {"type": "number"},
                                    "title": {"type": "string"},
                                    "employer": {"type": "string"}
                                },
                            }
                        }
                    }
                },

                "skills": {
                    "type": "object",
                    "properties": {
                        "intelligence": {"type": "string"},
                        "expertise": {"type": "array", "items": {"type": "string"}},
                        "hard_skills": {"type": "array", "items": {"type": "string"}},
                        "soft_skills": {"type": "array", "items": {"type": "string"}},
                        "languages": {"type": "array", "items": {"type": "string"}},
                    }
                },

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
    }
    return persona_schema