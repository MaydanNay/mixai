async def fin_schema(count):
    schema_fin = {
        "type": "array",
        "minItems": count,
        "maxItems": count,
        "items": {
            "type": "object",
            "required": ["financial", "typical_active_hours"],
            "properties": {
                "financial": {
                    "type": "object",
                    "properties": {
                        "income_monthly": {"type": ["number", "null"]},
                        "income_type": {"type": ["string", "null"]},
                        "income_sources": {"type": "array", "items": {"type": "string"}},
                        "expenses_monthly": {"type": ["number", 0]},
                        "expenses_breakdown": {"type": "object"},
                        "savings_rate": {"type": ["number", 0]},
                        "savings": {"type": ["number", 0]},
                        "debt_total": {"type": ["number", 0]},
                        "assets_summary": {"type": "array", "items": {"type": "string"}},
                        "monthly_debt_payment": {"type": ["number", "null"]},
                        "credit_score_sim": {"type": ["number", "null"]},
                        "credit_history": {"type": ["number", 0]},
                        "credit_frequency": {"type": ["string", "null"]},
                        "price_sensitivity": {"type": ["string", "null"]},
                        "budget_allocations": {
                            "type": "object",
                            "properties": {
                            }
                        },
                        "budget_for_product": {"type": ["number", "null"]},
                        "financial_goals": {"type": "array", "items": {"type": "string"}},
                        "risk_tolerance": {"type": "string"},
                        "financial_shock_resilience_months": {"type": ["number", "null"]},

                    }
                },

                "typical_active_hours": {
                    "type": "object",
                    "properties": {
                        "daily_routine": {"type": "string"},
                        "social_circle_size": {
                            "type": "object",
                            "properties": {
                                "start": {"type": "datetime"},
                                "end": {"type": "datetime"},
                            }
                        },
                        "weekend_behavior": {"type": "string"},
                        "vacation_patterns": {
                            "type": "object",
                            "properties": {
                                "frequency": {"type": "string"},
                                "preferred_destination": {"type": "string"},
                            }
                        },
                    }
                },
            }
        }
    }

    return schema_fin