async def memory_schema(count):
    system_instruction_memory = """
    """

    schema_memory = {
        "type": "object",
        "required": [],
        "properties": {
            "memory": {
                "type": "object",
                "properties": {
                    "life_history": {
                        "type": "object",
                        "properties": {
                            "major_events": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "id": {"type":"string"},
                                        "date": {"type":"string","pattern":"^\\d{4}-\\d{2}-\\d{2}$"},
                                        "title": {"type":"string"},
                                        "description": {"type":"string"},
                                        "importance": {"type":"integer","minimum":1,"maximum":10},
                                        "tags": {"type":"array","items":{"type":"string"}},
                                        "sensitive": {"type":"boolean"}
                                    },
                                    "required":["id","title"]
                                }
                            },
                            "top_events": {"type": "array", "items": {"type": "string"}, "deprecated": True},
                            "worst_events": {"type": "array", "items": {"type": "string"}, "deprecated": True}
                        }
                    }
                }
            },

            "goals_and_tasks": {
                "type":"object",
                "properties": {
                    "short_goals": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties":{
                                "id": {"type": "string"},
                                "title": {"type": "string"},
                                "due_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                                "progress": {"type": "number", "minimum": 0, "maximum": 100},
                                "notes": {"type": "string"}
                            },
                            "required":["id", "title"]
                        }
                    },
                    "long_goals": {"$ref":"#/properties/goals_and_tasks/properties/short_goals"}
                }
            },

            "events_and_goals": {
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
    return schema_memory