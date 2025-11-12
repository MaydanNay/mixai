# src/modules/clients/community_agents/schemas/sociology.py

import json

async def get_sociology_schema(count, profile):
    type = "sociology"
    system_instruction_sociology = f"""
        Ты — генератор подробных социальных данных агента.
        Вход: JSON-объект profile (полный профиль агента), который нужно проанализировать.
        Задача: на основе profile сгенерировать ТОЛЬКО JSON-объект(ы) соответствующие схеме {type}.
        Возвращай ровно {count} объектов внутри поля \"{type}\" — т.е. объект {{ \"{type}\": [...] }}.

        Правила:
        - Числовые значения в пределах указанных диапазонов.
        - Используй страну/пол/возраст и другие данные из profile для приоритета генерации {type}.
        - Поддерживай согласованность данных
        - Если не хватает информации, делай реалистичные предположения и помечай их в поле `inference_notes`.

        profile:\n {json.dumps(profile, ensure_ascii=False)}
    """

    schema_sociology = {
        "type": "object",
        "required": ["communication", "social_and_relationships"],
        "additionalProperties": False,
        "properties": {
            # Коммуникация
            "communication": {
                "type": "object",
                "required": [
                    "tone", "communication_style", "humor_style", "verbosity", "use_emojis", "response_latency_distribution",
                    "message_length_distribution", "online_presence", "ask_question_propensity", "message_style_examples"
                ],
                "additionalProperties": False,
                "properties": {
                    # Тон
                    "tone": {"type": "string"},
                    
                    # Стиль общения
                    "communication_style": {"type": "string"},
                    
                    # Стиль юмора
                    "humor_style": {"type": "string"},
                    
                    # Многословность
                    "verbosity": {"type": "string"},

                    # Использовать эмодзи
                    "use_emojis": {"type": "boolean"},

                    # Распределение задержки ответа
                    "response_latency_distribution": {
                        "type": "object",
                        "required": ["mean_minutes", "sd_minutes", "min", "max"],
                        "additionalProperties": False,
                        "properties": {
                            # Среднее количество минут
                            "mean_minutes": {"type": "number", "minimum": 0},
                            # sd минуты
                            "sd_minutes": {"type": "number", "minimum": 0},
                            # Минимум
                            "min": {"type": "number", "minimum": 0},
                            # Максимум
                            "max": {"type": "number", "minimum": 0},
                        }
                    },

                    # ПОД ВОПРОСОМ
                    "message_length_distribution": {
                        "type": "object",
                        "required": ["mean_words", "sd_words"],
                        "additionalProperties": False,
                        "properties": {
                            # Злые слова
                            "mean_words": {"type": "number", "minimum": 0},
                            # sd слова
                            "sd_words": {"type": "number", "minimum": 0},
                        }
                    },

                    # Онлайн присутствие
                    "online_presence": {
                        "type": "object",
                        "required": ["platforms", "activity_description", "online_offline_ratio"],
                        "additionalProperties": False,
                        "properties": {
                            # Платформа
                            "platforms":  {"type": "array", "items": {"type": "string"}},
                            # Описание деятельности
                            "activity_description": {"type": "string"},
                            # Соотношение онлайн/офлайн
                            "online_offline_ratio": {"type": "number", "minimum": 0, "maximum": 1}
                        }
                    },

                    # Склонность задавать вопросы 
                    "ask_question_propensity": {"type": "number", "minimum": 0, "maximum": 1},
                    
                    # Примеры стилей сообщений
                    "message_style_examples": {"type": "array", "items": {"type": "string"}},
                }
            },

            # Социальные отношения
            "social_and_relationships": {
                "type": "object",
                "required": [
                    "family_structure", "social_circle_size", "social_support_score",
                    "influencers", "network_diversity", "bridging_score", "perceived_status_in_community", "civic_engagement", 
                    "community_roles", "memberships", "meeting_frequency", "mobility", "stigma_or_discrimination_flags", "notes"  
                ],
                "additionalProperties": False,
                "properties": {
                    # Семейная структура
                    "family_structure": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["role", "age", "relation_status"],
                            "additionalProperties": False,
                            "properties": {
                                # Роль
                                "role": {"type": "string"},
                                # Возраст
                                "age": {"type": "integer", "minimum": 0},
                                # Статус отношений
                                "relation_status": {"type": ["string", "null"]}
                            },
                        }
                    },

                    # Размер социального круга
                    "social_circle_size": {
                        "type": "object",
                        "required": ["best_friends", "friends", "acquaintances", "colleagues"],
                        "additionalProperties": False,
                        "properties": {
                            # Лучшие друзья
                            "best_friends": {"type": "integer", "minimum": 0},
                            # Друзья
                            "friends": {"type": "integer", "minimum": 0},
                            # Знакомые 
                            "acquaintances": {"type": "integer", "minimum": 0},
                            # Коллеги
                            "colleagues": {"type": "integer", "minimum": 0}
                        }
                    },

                    # Социальная поддержка оценка
                    "social_support_score": {"type": "number", "minimum": 0, "maximum": 1},

                    # Инфлюенсеры
                    "influencers": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["name", "platform", "influence_score"],
                            "additionalProperties": False,
                            "properties": {
                                "name": {"type": ["string", "null"]},
                                "platform": {"type": ["string", "null"]},
                                "influence_score": {"type": "number", "minimum": 0, "maximum": 1}
                            }
                        }
                    },

                    # Разнообразие сетей
                    "network_diversity": {"type": "number", "minimum": 0, "maximum": 1},

                    # Переходный балл
                    "bridging_score": {"type": "number", "minimum": 0, "maximum": 1},

                    # Воспринимаемый статус в сообществе
                    "perceived_status_in_community": {"type": "string", "enum": ["low", "medium", "high"]},

                    # Гражданская активность
                    "civic_engagement": {
                        "type": "object",
                        "required": ["votes_last_election", "volunteer_hours_per_month", "member_of_community_org", "community_orgs"],
                        "additionalProperties": False,
                        "properties": {
                            # Голоса последних выборов
                            "votes_last_election": {"type": "boolean"},
                            # Количество часов волонтерской работы в месяц
                            "volunteer_hours_per_month": {"type": "number", "minimum": 0},
                            # Член общественной организации
                            "member_of_community_org": {"type": "boolean"},
                            # Общественные организации
                            "community_orgs": {"type": "array", "items": {"type": "string"}}
                        }
                    },

                    # Роли сообщества
                    "community_roles": {"type": "array", "items": {"type": "string"}},
                    
                    # Членство
                    "memberships": {"type": "array", "items": {"type": "string"}}, 

                    # Частота встреч
                    "meeting_frequency": {"type": "string"},

                    # Мобильность
                    "mobility": {
                        "type": "object",
                        "required": ["relocations_last_5y", "last_relocation_year"],
                        "additionalProperties": False,
                        "properties": {
                            # Переезды за последние 5 лет
                            "relocations_last_5y": {"type": "integer", "minimum": 0},
                            # Год последнего переезда
                            "last_relocation_year": {"type": ["integer", "null"]}
                        }
                    },

                    # Стигматизация или дискриминация флаги
                    "stigma_or_discrimination_flags": {"type": "array", "items": {"type": "string"}},
                    
                    # Примечание
                    "notes": {"type": "string"},

                    # Происхождение
                    # "provenance": {
                    #     "type": "object",
                    #     "additionalProperties": False,
                    #     "properties": {
                    #         "is_synthetic": {"type": "boolean"},
                    #         "generator_seed": {"type": ["string", "null"]},
                    #         "confidence_score": {"type": "number", "minimum": 0, "maximum": 1}
                    #     },
                    # }
                }
            },
        }
    }
    
    schema = {
        "type": "object",
        "required": ["sociology"],
        "additionalProperties": False,
        "properties": {
            "sociology": {
                "type": "array",
                "minItems": count,
                "maxItems": count,
                "items": schema_sociology
            }
        },
    }

    example = {
        "sociology": [{
            "communication": {
                "tone": "direct, pragmatic",
                "communication_style": "concise_directive",
                "humor_style": "сухой, ироничный",
                "verbosity": "low",
                "use_emojis": False,
                "response_latency_distribution": {
                    "mean_minutes": 5.0,
                    "sd_minutes": 12.0,
                    "min": 0.5,
                    "max": 1440.0
                },
                "message_length_distribution": {
                    "mean_words": 35.0,
                    "sd_words": 28.0
                },
                "online_presence": {
                    "platforms": ["Telegram", "Email", "LinkedIn", "YouTube"],
                    "activity_description": "Регулярная активность в Telegram (технические посты, быстрые оповещения). Редкие публикации в LinkedIn (результаты проектов, рекрутинг). Пасcивный просмотр и обучение на YouTube.",
                    "online_offline_ratio": 0.30
                },
                "ask_question_propensity": 0.28,
                "message_style_examples": [
                    "Коротко: да, сделаем. Оценка — 3 дня. Что нужно чтобы начать?",
                    "Поясню по пунктам: 1) проблема, 2) решение, 3) ресурсы. Нужны данные по API.",
                    "Не вижу смысла в обсуждении без метрик. Присылай метрики — отвечу."
                ]
            },
            "social_and_relationships": {
                "family_structure": [
                    {"role": "Отец", "age": 47, "relation_status": "в браке"},
                    {"role": "Мать", "age": 44, "relation_status": "в браке"},
                    {"role": "Брат", "age": 19, "relation_status": None},
                    {"role": "Брат", "age": 15, "relation_status": None},
                    {"role": "Сестра", "age": 13, "relation_status": None}
                ],
                "social_circle_size": {
                    "best_friends": 3,
                    "friends": 12,
                    "acquaintances": 60,
                    "colleagues": 8
                },
                "social_support_score": 0.82,
                "influencers": [
                    {"name": "Andrej Karpathy", "platform": "X/Twitter", "influence_score": 0.72},
                    {"name": "Lex Fridman", "platform": "YouTube", "influence_score": 0.58},
                    {"name": "Paul Graham", "platform": "Essays/Blog", "influence_score": 0.46}
                ],
                "network_diversity": 0.6,
                "bridging_score": 0.52,
                "perceived_status_in_community": "medium",
                "civic_engagement": {
                    "votes_last_election": True,
                    "volunteer_hours_per_month": 2.0,
                    "member_of_community_org": True,
                    "community_orgs": ["Локальный стартап-хаб", "Клуб хакатонов"]
                },
                "community_roles": ["ментор в стартап-хабе", "организатор технических митапов"],
                "memberships": ["Startup Community Ural'sk", "Hackathons Club"],
                "meeting_frequency": "monthly",
                "mobility": {
                    "relocations_last_5y": 1,
                    "last_relocation_year": 2022
                },
                "stigma_or_discrimination_flags": [],
                "notes": "Технический основатель с активной локальной сетью; уважаем в региональной стартап-экосистеме. Некоторые поля (влияния, volunteer_hours) — реалистичные предположения на основании профиля агента."
            }
        }]
    }

    return system_instruction_sociology, example, schema