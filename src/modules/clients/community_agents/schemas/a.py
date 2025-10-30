count = 30

a = {



    
}

safety_flags = {
    "type": "object",
    "required": [],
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