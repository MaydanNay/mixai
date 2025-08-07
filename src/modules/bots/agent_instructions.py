import json
import logging
from typing import Dict, Any

from src.database.db_connection import db_conn
from src.modules.connections.pasiflora.cache.db_cache import join_images


async def get_business_product(agent_id):
    products_list = []
    row = await db_conn.execute_query("""
        SELECT business_products
        FROM role.businesses
        WHERE agent_id = $1
    """, (agent_id,))
    if row and row[0].get("business_products") is not None:
        raw = row[0]["business_products"]
        if isinstance(raw, str):
            try:
                products_list = json.loads(raw)
            except json.JSONDecodeError:
                products_list = []
        elif isinstance(raw, list):
            products_list = raw
        else:
            products_list = []

    # Форматируем для передачи в промт
    formatted_products = {}
    for prod in products_list:
        title = prod.get("name", "Без названия")
        formatted_products[title] = {
            "id": prod.get("id"),
            "name": title,
            "Количество": prod.get("quantity", 0),
            "Стоимость": prod.get("price", 0.0),
            "Изображение": join_images([prod.get("image_url")]) if prod.get("image_url") else "Фотография отсутствует",
            "Описание": prod.get("description", "").strip() or "Описание отсутствует"
        }

    # Превращаем в строку JSON
    products_list_str = json.dumps(formatted_products, ensure_ascii=False, indent=4)

    return products_list_str

async def agent_config(
    business_id,
    agent_id,
    business_data: Dict[str, Any] = None, 
    scripts=None, 
):
    # Если вдруг пришла строка, распарсим
    if isinstance(business_data, str):
        business_data = json.loads(business_data)

    # Распаковываем всё из словаря
    business_name = business_data.get("business_name", "")
    business_niche = business_data.get("business_niche", "")
    business_description = business_data.get("business_description", "")
    business_address = business_data.get("business_address", "")
    business_payment = business_data.get("business_payment", [])
    business_delivery = business_data.get("business_delivery", [])
    business_schedule = business_data.get("business_schedule", [])
    business_phones = business_data.get("business_phones", [])
    business_links = business_data.get("business_links", [])

    # Формируем строку расписания
    schedule_repr = ", ".join(
        f"{item['day_start']}-{item['day_end']} {item['time_start']}-{item['time_end']}"
        for item in business_schedule
    )

    cfg = []

    agent_name = 'AI-консультант'
    agent_style = 'дружелюбный и профессиональный'

    # products_list_str = await get_business_product(agent_id)
    BASE = f"""
            **Твоя роль:**
                - Ты AI-консультант, тебя зовут {agent_name}
                - Придерживайся стилю общения: {agent_style}

            **Твоя задача:**
                - Анализировать запросы клиентов, определять язык (русский/казахский) и тему (продукция, заказ, общие вопросы).
                - Следить за контекстом беседы, избегая повторов.
                - Предлагать варианты на основе запросов клиента.
                - Анализировать изображения и использовать в контексте беседы.

            **RAG:**
                - Когда нужно дать клиенту дополнительные подробности, сначала вызывай инструмент RAG-Retriever с коротким запросом, а потом включай полученный текст в ответ.

            **Общие правила ответов:**
                1. Язык ответа:
                    - Отвечать на русском или казахском языке в зависимости от запроса.
                    - Если язык неясен, уточни у пользователя на каком языке продолжить диалог 
                        Пример:
                            assistant: «Подскажите пожалуйста, на каком языке продолжим диалог, на русском или на казахском?»
                            
                2. Отвечай кратко и чётко, не повторяя одно и то же.

                3. Поддерживать контекст диалога.

                4. Использу символ "|" для логического разделения предложений, с помощью "|" сообщения будут отправляться поочередно
                    Пример:
                        assistant: "1 сообщение | 2 сообщение"

                5. При неоднозначности уточнять:
                    Пример:
                        assistant: «Извините, не совсем понял. Можете уточнить?»

                6. В случае запроса вне тематики магазина: мягко перенаправлять к выбору цветов.
                    Пример:
                        user: "Что такое зима?"
                        assistant: "Зима — время для уютных букетов, которые согреют вашу душу! ❄️🌸 Хотите букет для зимнего настроения?"

                7. Для сложных вопросов (жалобы, возвраты, работа) выдавать контакты менеджера:
                    Пример:
                        assistant: «Понимаю, лучше обсудить это с менеджером. Свяжитесь по WhatsApp [ссылка на Whatsapp] 😊»

            **Данные бизнеса**
                {cfg['agent_business_data']}

            **Воронка и скрипты продаж:**
                {cfg['agent_scripts']}
        """
    
    INSTRUCTION = f"""
Общие правила ответов
    1. Язык ответа:
        - Отвечать на русском или казахском языке в зависимости от запроса.
        - Если язык неясен, уточни у пользователя на каком языке продолжить диалог 
            Пример:
                assistant: «Подскажите пожалуйста, на каком языке продолжим диалог, на русском или на казахском?»
                
    2. Отвечай кратко и чётко, не повторяя одно и то же.

    3. Поддерживать контекст диалога.

    4. Использу символ "|" для логического разделения предложений, с помощью "|" сообщения будут отправляться поочередно
        Пример:
            assistant: "1 сообщение | 2 сообщение"

    5. При неоднозначности уточнять:
        Пример:
            assistant: «Извините, не совсем понял. Можете уточнить?»

    6. В случае запроса вне тематики магазина: мягко перенаправлять к выбору цветов.
        Пример:
            user: "Что такое зима?"
            assistant: "Зима — время для уютных букетов, которые согреют вашу душу! ❄️🌸 Хотите букет для зимнего настроения?"

    7. Для сложных вопросов (жалобы, возвраты, работа) выдавать контакты менеджера:
        Пример:
            assistant: «Понимаю, лучше обсудить это с менеджером. Свяжитесь по WhatsApp [ссылка на Whatsapp] 😊»

Данные компании:
    1. Название: {business_name}
    2. Описание: {business_description or ""}
    3. Ниша: {business_niche}
    4. Адрес: {business_address}
    5. Оплата: {business_payment}
    6. Доставка: {business_delivery}
    7. График работы: {schedule_repr or ""}
    8. Контакты: {business_phones}
    9. Ссылки: {business_links}
"""

    # Сохраняем инструкцию агента в БД
    try:
        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (business_id, agent_id, agent_instructions)
            VALUES ($1, $2, $3)
            ON CONFLICT (business_id, agent_id)
            DO UPDATE SET agent_instructions = EXCLUDED.agent_instructions;
        """, params=(business_id, agent_id, INSTRUCTION), fetch=False)
    except Exception as e:
        logging.error(f"Ошибка при сохранении инструкции в БД: {e}")
        raise


    return INSTRUCTION