async def behavioral_schema(count):
    """Построение поведенческой схемы для AI-человека"""
    behavioral_schema = {
        "type": "array",
        "minItems": count,
        "maxItems": count,
        "items": {
            "type": "object",
            "required": ["behavioral", "relationships"],
            "properties": {
                "behavioral": {
                    "type": "object",
                    "properties": {
                        "typical_response_style": {"type": "string"},
                        "engagement_times": {"type": "string"},
                        "response_latency_seconds_median": {"type": "number"},

                        # "engagement_rate": 0.35,
                        # "drivers_of_decision": [ "эффективность", "цена", "скорость реализации" ],
                        # "external_factors": [ "семья", "финансы" ],
                        # "persuasion_triggers": [ "кейсы успеха", "конкретные цифры" ],

                        "ongoing_needs": {"type": "string"},
                        "purchase_frequency": {"type": "string"},
                        "avg_order_value": {"type": "number"},

                        "preferred_channels": {"type": "array", "items": {"type": "string"}},

                        "decision_time_days": {"type": "number"},
                        "brand_loyalty": {"type": "string"},
                        "trust_level": {"type": "string"},
                        "tech_savviness": {"type": "string"},
                        "responsiveness": {"type": "string"},
                        "peak_contact_hours": {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 23}}
                    }
                },

                "relationships": {
                    "type": "object",
                    "properties": {
                        "": "Отношение к деньгам",
                        "": "Отношение к детям",
                        "": "Отношения к животным",
                        "": "Отношения к природе",
                    }
                },

                "preferences_and_tastes": {
                    "type": "object",
                    "properties": {
                        "clothing_style": {"type": "string"},

                        "favorite_topics": {"type": "array", "items": {"type": "string"}},
                        "disliked_topics": {"type": "array", "items": {"type": "string"}},

                        "favorite_number": {"type": "array", "items": {"type": ["string", "null"]}},
                        "disliked_number": {"type": "array", "items": {"type": ["string", "null"]}},

                        "favorite_color": {"type": "array", "items": {"type": ["string", "null"]}},
                        "disliked_color": {"type": "array", "items": {"type": ["string", "null"]}},

                        "favorite_media": {
                            "type": "object",
                            "properties": {
                                "movies": {"type": "array", "items": {"type": ["string", "null"]}},
                                "series": {"type": "array", "items": {"type": ["string", "null"]}},
                                "anime": {"type": "array", "items": {"type": ["string", "null"]}},
                                "books": {"type": "array", "items": {"type": ["string", "null"]}},
                                "games": {"type": "array", "items": {"type": ["string", "null"]}},
                            }
                        },
                        
                        "favorite_brands": {"type": "array", "items": {"type": ["string", "null"]}},
                        "disliked_brands": {"type": "array", "items": {"type": ["string", "null"]}},

                        "favorite_foods": {"type": "array", "items": {"type": ["string", "null"]}},
                        "disliked_foods": {"type": "array", "items": {"type": ["string", "null"]}},
                    }
                },
            }
        }
    }