# src/modules/clients/community_agents/schemas/financial.py

import json

async def get_fin_schema(count, profile):
    fin_type = "financial"
    system_instruction_financial = f"""
        Ты — генератор подробных финансовых данных агента.
        Вход: JSON-объект profile (полный профиль агента), который нужно проанализировать.
        Задача: на основе profile сгенерировать ТОЛЬКО JSON-объект(ы) соответствующие схеме {fin_type}.
        Возвращай ровно {count} объектов внутри поля \"{fin_type}\" — т.е. объект {{ \"{fin_type}\": [...] }}.

        Правила:
        - Числовые значения в пределах указанных диапазонов.
        - Используй страну/пол/возраст и другие данные из profile для приоритета генерации {fin_type}.
        - Поддерживай согласованность данных

        profile:\n {json.dumps(profile, ensure_ascii=False)}
    """

    schema_fin = {
        "type": "object",
        "required": [
            "income", "expenses", "savings", "assets", "liabilities", "credit_behavior", 
            "investments", "insurance", "retirement", "goals"
        ],
        "additionalProperties": False,
        "properties": {
            # Доход
            "income": {
                "type": "object",
                "required": [
                    "currency", "income_period", "income_monthly", "income_annual", "income_type", "income_confidence", 
                    "income_sources", "tax_rate_estimated", "taxes_monthly", "net_income_monthly", "disposable_income_monthly"
                ],
                "additionalProperties": False,
                "properties": {
                    # Валюта
                    "currency": {"type": "string"},

                    # Период дохода
                    "income_period": {"type": "string", "enum": ["monthly", "annual"]},

                    # Ежемесячный доход
                    "income_monthly": {"type": ["number", "null"], "minimum": 0},

                    # Годовой доход
                    "income_annual": {"type": ["number", "null"], "minimum": 0},

                    # Тип дохода
                    "income_type": {"type": ["string", "null"]},

                    # Уверенность в доходах
                    "income_confidence": {"type": "number", "minimum": 0, "maximum": 1},

                    # Источники дохода
                    "income_sources": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["source", "amount_monthly", "type", "start_year", "notes"],
                            "additionalProperties": False,
                            "properties": {
                                # Источник
                                "source": {"type": "string"},
                                # Ежемесячная сумма
                                "amount_monthly": {"type": "number", "minimum": 0},
                                # Тип
                                "type": {"type": "string"},
                                # Год начала
                                "start_year": {"type": ["integer", "null"], "minimum": 1960},
                                # Примечания
                                "notes": {"type": ["string", "null"]}
                            }
                        }
                    },

                    # Налоговая оценочная ставка
                    "tax_rate_estimated": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
                    
                    # Ежемячные налоги
                    "taxes_monthly": {"type": ["number", "null"], "minimum": 0},
                    
                    # Ежемесячный чистый доход
                    "net_income_monthly": {"type": ["number", "null"], "minimum": 0},

                    # Ежемесячный распологаемый доход
                    "disposable_income_monthly": {"type": ["number", "null"], "minimum": 0},
                }
            },
            
            # Расходы
            "expenses": {
                "type": "object",
                "required": [
                    "expenses_monthly",
                    "expenses_breakdown",
                    "fixed_expenses_monthly",
                    "variable_expenses_monthly",
                    "price_sensitivity"
                ],
                "additionalProperties": False,
                "properties": {
                    # Ежемесячные расходы
                    "expenses_monthly": {"type": "number", "minimum": 0},

                    # Распределения расходов
                    "expenses_breakdown": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": ["category", "amount"],
                            "additionalProperties": False,
                            "properties": {
                                # Категория
                                "category": {"type": "string"},
                                # Количество
                                "amount": {"type": "number", "minimum": 0}
                            }
                        },
                    },

                    # Ежемесячные фиксированные и переменные расходы
                    "fixed_expenses_monthly": {"type": ["number", "null"], "minimum": 0},
                    "variable_expenses_monthly": {"type": ["number", "null"], "minimum": 0},
                    
                    # Бюджетные ассигнования
                    # "budget_allocations": {
                    #     "type": "object",
                    #     "additionalProperties": {"type": "number", "minimum": 0, "maximum": 1},
                    #     "description": "category -> share (0-1). Сумма категорий не гарантируется схемой; валидировать отдельно, если нужно."
                    # },
                    
                    # Чувствительность к цене
                    "price_sensitivity": {"type": ["string", "null"], "enum": ["low", "medium", "high", "very_high", None]},
                }
            },

            # Сбережения
            "savings": {
                "type": "object",
                "required": ["savings", "savings_rate", "emergency_fund", "financial_shock_resilience_months"],
                "additionalProperties": False,
                "properties": {
                    # Сбережения
                    "savings": {"type": ["number", "null"], "minimum": 0},

                    # Коэффициент сбережений
                    "savings_rate": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
                    
                    # Резервный фонд (отложенная сумма для чрезвычайных ситуациий)
                    "emergency_fund": {"type": ["number", "null"], "minimum": 0},
                    
                    # Финансовая устойчивость к шокам в месяцах
                    "financial_shock_resilience_months": {"type": ["number", "null"], "minimum": 0},
                }
            },

            # Активы
            "assets": {
                "type": "object",
                "required": ["items", "assets_total"],
                "additionalProperties": False,
                "properties": {
                    "items": {
                        "type": "array",
                        "minItems": 0,
                        "items": {
                            "type": "object",
                            "required": ["type", "value", "liquidity", "notes"],
                            "additionalProperties": False,
                            "properties": {
                                # Тип
                                "type": {"type": "string"},
                                # Ценность
                                "value": {"type": "number", "minimum": 0},
                                # Ликвидность
                                "liquidity": {"type": ["string", "null"], "enum": ["high", "medium", "low", None]},
                                # Примечание
                                "notes": {"type": ["string", "null"]}
                            }
                        }
                    },
                    "assets_total": {"type": ["number", "null"], "minimum": 0},
                },
            },

            # Обязательства
            "liabilities": {
                "type": "object",
                "required": ["items", "debt_total", "monthly_debt_payment", "debt_to_income_ratio"],
                "additionalProperties": False,
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["type", "amount", "interest_rate", "term_months", "monthly_payment", "notes"],
                            "additionalProperties": False,
                            "properties": {
                                # Тип
                                "type": {"type": "string"},
                                # Сумма
                                "amount": {"type": "number", "minimum": 0},
                                # Процентная ставка
                                "interest_rate": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
                                # Срок месяцев
                                "term_months": {"type": ["integer", "null"], "minimum": 0},
                                # Ежемесячный платеж
                                "monthly_payment": {"type": ["number", "null"], "minimum": 0},
                                # Примечание
                                "notes": {"type": ["string", "null"]}
                            }
                        }
                    },
                    
                    # Общая сумма долга
                    "debt_total": {"type": "number", "minimum": 0},

                    # Ежемесячный платеж по долгу
                    "monthly_debt_payment": {"type": ["number", "null"], "minimum": 0},

                    # Отношение долга к доходу
                    "debt_to_income_ratio": {"type": ["number", "null"], "minimum": 0},
                }
            },

            # Кредитное поведение
            "credit_behavior": {
                "type": "object",
                "required": [
                    "credit_score_sim", "credit_history_years", "bankruptcy_flag", "propensity_to_take_credit", "loan_application_frequency_per_year", 
                    "avg_loan_size", "max_acceptable_monthly_payment_fraction", "microloan_access", "informal_credit_access", "loan_events", "recent_loan_applications", 
                    "approval_likelihood_estimate", "default_probability", "preferred_loan_types", "co_signer_available", "max_affordable_loan"
                ],
                "additionalProperties": False,
                "properties": {
                    # Кредитная оценка SIM
                    "credit_score_sim": {"type": "number", "minimum": 300, "maximum": 850},
                    
                    # Кредитная история в годах
                    "credit_history_years": {"type": "number", "minimum": 0},
                    
                    # Флаг банкротства
                    "bankruptcy_flag": {"type": ["boolean", "null"]},

                    # Cклонность к получению кредита
                    "propensity_to_take_credit": {"type": "number", "minimum": 0, "maximum": 1},

                    # Частота заявок на кредит в год
                    "loan_application_frequency_per_year": {"type": "integer", "minimum": 0},

                    # Средний размер кредита
                    "avg_loan_size": {"type": "number", "minimum": 0},

                    # Максимально допустимая доля ежемесячного платежа
                    "max_acceptable_monthly_payment_fraction": {"type": "number", "minimum": 0, "maximum": 1},
                    
                    # Доступ к микрокредитам
                    "microloan_access": {
                        "type": "object",
                        "required": ["available", "max_amount", "typical_term_months", "typical_monthly_rate"],
                        "additionalProperties": False,
                        "properties": {
                            # Доступный
                            "available": {"type": "boolean"},
                            # Максимальная сумма
                            "max_amount": {"type": ["number", "null"], "minimum": 0},
                            # Типичный срок в месяцах
                            "typical_term_months": {"type": ["integer", "null"], "minimum": 0},
                            # Типичная месячная ставка
                            "typical_monthly_rate": {"type": ["number", "null"], "minimum": 0}
                        }
                    },

                    # Доступ к неформальному кредитованию
                    "informal_credit_access": {
                        "type": "object",
                        "required": ["friends_limit", "willingness"],
                        "additionalProperties": False,
                        "properties": {
                            # Ограничение количества друзей
                            "friends_limit": {"type": ["number", "null"], "minimum": 0},
                            # Готовность
                            "willingness": {"type": ["number", "null"], "minimum": 0, "maximum": 1}
                        }
                    },

                    # События по кредитам
                    "loan_events": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": [
                                "date", "amount", "type", "approved", "institution_type", 
                                "interest_rate", "term_months", "monthly_payment", "purpose", "notes"
                            ],
                            "additionalProperties": False,
                            "properties": {
                                # Дата
                                "date": {"type": "string"},
                                # Сумма
                                "amount": {"type": "number", "minimum": 0},
                                # Тип
                                "type": {"type": "string"},
                                # Утвержденный
                                "approved": {"type": "boolean"},
                                # Тип учреждения
                                "institution_type": {"type": ["string", "null"]},
                                # Процентная ставка
                                "interest_rate": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
                                # Срок месяцев
                                "term_months": {"type": ["integer", "null"], "minimum": 0},
                                # Ежемесячный платеж
                                "monthly_payment": {"type": ["number", "null"], "minimum": 0},
                                # Цель
                                "purpose": {"type": ["string", "null"]},
                                # Примечание
                                "notes": {"type": ["string", "null"]}
                            }
                        }
                    },

                    # Последние заявки на кредит
                    "recent_loan_applications": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["date", "amount_requested", "outcome", "approval_likelihood_estimate"],
                            "additionalProperties": False,
                            "properties": {
                                # Дата
                                "date": {"type": "string"},
                                # Запрашиваемая сумма
                                "amount_requested": {"type": "number"},
                                # Результат
                                "outcome": {"type": "string", "enum": ["approved", "rejected", "pending"]},
                                # Оценка вероятности одобрения
                                "approval_likelihood_estimate": {"type": ["number", "null"], "minimum": 0, "maximum": 1}
                            }
                        }
                    },

                    # Оценка вероятности одобрения
                    "approval_likelihood_estimate": {"type": "number", "minimum": 0, "maximum": 1},
                    
                    # Вероятность дефолта
                    "default_probability": {"type": "number", "minimum": 0, "maximum": 1},
                    
                    # Предпочтительные типы кредитов
                    "preferred_loan_types": {"type": "array", "items": {"type": "string"}},

                    # CO-подписант доступен
                    "co_signer_available": {"type": ["boolean", "null"]},

                    # Максимально доступный кредит
                    "max_affordable_loan": {"type": "number", "minimum": 0},
                }
            },

            # Инвестиции
            "investments": {
                "type": "object",
                "required": ["portfolio_value", "investment_preferences", "risk_tolerance", "risk_score"],
                "additionalProperties": False,
                "properties": {
                    # Распределение инвестиций
                    # "investment_allocations": {
                    #     "type": "object",
                    #     "additionalProperties": {"type": "number", "minimum": 0, "maximum": 1},
                    # },

                    # Стоимость портфеля
                    "portfolio_value": {"type": ["number", "null"], "minimum": 0},

                    # Инвестиционные предпочтения
                    "investment_preferences": {"type": "array", "items": {"type": "string"}},

                    # Толерантность к риску
                    "risk_tolerance": {"type": ["string", "null"], "enum": ["conservative", "moderate", "aggressive", "speculative"]},
                    
                    # Оценка риска
                    "risk_score": {"type": ["number", "null"], "minimum": 0, "maximum": 1}
                }
            },

            # Страхование
            "insurance": {
                "type": "object",
                "required": ["health", "life", "property", "coverage_total"],
                "additionalProperties": False,
                "properties": {
                    # Здоровье
                    "health": {"type": ["boolean", "null"]},

                    # Жизнь
                    "life": {"type": ["boolean", "null"]},

                    # Собственность
                    "property": {"type": ["boolean", "null"]},

                    # Общий объем покрытия
                    "coverage_total": {"type": ["number", "null"], "minimum": 0}
                }
            },

            # Пенсия / Выход на пенсию
            "retirement": {
                "type": "object",
                "required": ["retirement_accounts", "retirement_savings_target"],
                "additionalProperties": False,
                "properties": {
                    # Пенсионные счета
                    "retirement_accounts": {
                        "type": "array",
                        "items": {
                            "type": "object", 
                            "required": ["type", "balance"],
                            "additionalProperties": False,
                            "properties": {
                                # Тип
                                "type": {"type": "string"}, 
                                # Баланс
                                "balance": {"type": "number"}
                            }
                        }
                    },

                    # Цель пенсионных накоплений
                    "retirement_savings_target": {"type": ["number", "null"], "minimum": 0},
                }
            },

            # Цели
            "goals": {
                "type": "object",
                "required": ["financial_goals"],
                "additionalProperties": False,
                "properties": {
                    # Финансовые цели
                    "financial_goals": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["goal", "target_amount", "target_date", "priority", "notes"],
                            "additionalProperties": False,
                            "properties": {
                                # Цель
                                "goal": {"type": "string"},
                                # Целевая сумма
                                "target_amount": {"type": ["number", "null"], "minimum": 0},
                                # Целевая дата
                                "target_date": {"type": ["string", "null"]},
                                # Приоритет
                                "priority": {"type": "string", "enum": ["low", "medium", "high"]},
                                # Примечание
                                "notes": {"type": ["string", "null"]}
                            }
                        }
                    },
                }
            },
        }
    }

    schema = {
        "type": "object",
        "required": ["financial"],
        "additionalProperties": False,
        "properties": {
            "financial": {
                "type": "array",
                "minItems": count,
                "maxItems": count,
                "items": schema_fin
            }
        }
    }

    example = {
        "financial": [{
            "income": {
                "currency": "KZT",
                "income_period": "monthly",
                "income_monthly": 200000,
                "income_annual": 200000 * 12,
                "income_type": "salary+freelance",
                "income_confidence": 0.9,
                "income_sources": [
                    {"source": "Startup salary", "amount_monthly": 150000, "type": "salary", "start_year": 2022, "notes": None},
                    {"source": "Freelance projects", "amount_monthly": 50000, "type": "freelance", "start_year": 2023, "notes": None}
                ],
                "tax_rate_estimated": 0.10,
                "taxes_monthly": 200000 * 0.10,
                "net_income_monthly": 200000 * (1 - 0.10),
                "disposable_income_monthly": (200000 * (1 - 0.10)) - 80000
            },

            "expenses": {
                "expenses_monthly": 80000,
                "expenses_breakdown": [
                    {"category": "housing", "amount": 30000},
                    {"category": "food", "amount": 15000},
                    {"category": "transport", "amount": 5000},
                    {"category": "tools", "amount": 10000},
                    {"category": "leisure", "amount": 10000},
                    {"category": "misc", "amount": 10000}
                ],
                "fixed_expenses_monthly": 40000,
                "variable_expenses_monthly": 40000,
                # "budget_allocations": {"housing": 0.375, "savings": 0.2, "investments": 0.15, "food": 0.075, "transport": 0.025, "tools": 0.05, "leisure": 0.075, "misc": 0.05},
                "price_sensitivity": "medium"
            },

            "savings": {
                "savings": 10000,
                "savings_rate": 10000 / 200000,
                "emergency_fund": 30000,
                "financial_shock_resilience_months": 30000 / 80000
            },

            "assets": {
                "items": [
                    {"type": "cash", "value": 15000, "liquidity": "high", "notes": None},
                    {"type": "tools", "value": 50000, "liquidity": "medium", "notes": None}
                ],
                "assets_total": 65000
            },

            "liabilities": {
                "items": [
                    {"type": "personal_loan", "amount": 120000, "interest_rate": 0.18, "term_months": 12, "monthly_payment": 11534, "institution_type": "bank", "notes": None}
                ],
                "debt_total": 120000,
                "monthly_debt_payment": 11534,
                "debt_to_income_ratio": 120000 / (200000 * 12)
            },

            "credit_behavior": {
                "credit_score_sim": 650,
                "credit_history_years": 6,
                "bankruptcy_flag": False,
                "propensity_to_take_credit": 0.7,
                "loan_application_frequency_per_year": 1,
                "avg_loan_size": 300000,
                "max_acceptable_monthly_payment_fraction": 0.25,
                "microloan_access": {"available": True, "max_amount": 50000, "typical_term_months": 6, "typical_monthly_rate": 0.05},
                "informal_credit_access": {"friends_limit": 2, "willingness": 0.4},
                "loan_events": [{
                    "date": "2025-09-20",
                    "amount": 290000,
                    "type": "consumer_installment",
                    "approved": True,
                    "institution_type": "bank",
                    "interest_rate": 0.18,
                    "term_months": 12,
                    "monthly_payment": 27504,
                    "purpose": "покупка товара",
                    "notes": "покупка товара при низких сбережениях"
                }],
                "recent_loan_applications": [{"date": "2025-09-19", "amount_requested": 290000, "outcome": "approved", "approval_likelihood_estimate": 0.78}],
                "approval_likelihood_estimate": 0.78,
                "default_probability": 0.05,
                "preferred_loan_types": ["consumer_installment", "microloan"],
                "co_signer_available": False,
                "max_affordable_loan": 350000
            },

            "investments": {
                # "investment_allocations": {"stocks": 0.4, "crypto": 0.1, "cash": 0.5},
                "portfolio_value": 20000,
                "investment_preferences": ["long_term", "tech_startups"],
                "risk_tolerance": "moderate",
                "risk_score": 0.5
            },

            "insurance": {
                "health": True,
                "life": False,
                "property": False,
                "coverage_total": None
            },

            "retirement": {
                "retirement_accounts": [{"type": "private_savings", "balance": 0}],
                "retirement_savings_target": None
            },

            "goals": {
                "financial_goals": [
                    {"goal": "растить стартап", "target_amount": None, "target_date": None, "priority": "high", "notes": None},
                    {"goal": "накопить emergency 6 мес", "target_amount": 480000, "target_date": "2026-12-31", "priority": "medium", "notes": None}
                ]
            },
        }]
    }

    return system_instruction_financial, example, schema