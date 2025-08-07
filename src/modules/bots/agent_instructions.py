import json
import logging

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

async def agent_instruction(business_id, agent_id, cfg):
    if isinstance(cfg, list):
        cfg = cfg[0] if cfg and isinstance(cfg[0], dict) else {}

    AGENT_ROLE = cfg.get('agent_role')
    AGENT_NAME = cfg.get('agent_name')
    AGENT_STYLE = cfg.get('agent_style')
    logging.info(f"AGENT_ROLE: {AGENT_ROLE}\n AGENT_NAME: {AGENT_NAME}\n AGENT_STYLE: {AGENT_STYLE}")

    BASE = f"""
        Ты {AGENT_ROLE} по имени {AGENT_NAME}, придерживайся стилю общения: {AGENT_STYLE}

        Твоя задача:
        - Анализировать запросы клиентов, определять язык (русский/казахский) и тему (продукция, заказ, общие вопросы).
        - Следить за контекстом беседы, избегая повторов.
        - Предлагать варианты на основе запросов клиента.
        - Анализировать изображения и использовать в контексте беседы.
    
        Общие правила ответов:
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
                assistant: "Зима - время для уютных букетов, которые согреют вашу душу! ❄️🌸 Хотите букет для зимнего настроения?"

        7. Для сложных вопросов (жалобы, возвраты, работа) выдавать контакты менеджера:
            Пример:
                assistant: «Понимаю, лучше обсудить это с менеджером. Свяжитесь по WhatsApp [ссылка на Whatsapp] 😊»
    """

    # Формируем данные компании
    raw = cfg.get("agent_business_data", {})
    if isinstance(raw, str):
        try:
            business_data = json.loads(raw)
        except json.JSONDecodeError:
            logging.error(f"Не удалось распарсить agent_business_data: {raw }")
            business_data = {}
    elif isinstance(raw, dict):
        business_data = raw 
    else:
        logging.error(f"agent_business_data оказалось не dict и не str, а {type(raw )}")
        business_data = {}

    # Формируем расписание
    schedule = business_data.get("business_schedule", [])
    business_schedule = ", ".join(
        f"{item.get('day_start','')}-{item.get('day_end','')} "
        f"{item.get('time_start','')}-{item.get('time_end','')}"
        for item in schedule if isinstance(item, dict)
    )

    BUSINESS_DATA = f"""
        Данные компании:
        1. Название: {business_data.get("business_name", "")}
        2. Описание: {business_data.get("business_description", "")}
        3. Ниша: {business_data.get("business_niche", "")}
        4. Адрес: {business_data.get("business_address", "")}
        5. Оплата: {business_data.get("business_payment", [])}
        6. Доставка: {business_data.get("business_delivery", [])}
        7. График работы: {business_schedule or ""}
        8. Контакты: {business_data.get("business_phones", [])}
        9. Ссылки: {business_data.get("business_links", [])}
    """

    SCRIPTS = f"""
        Воронка и скрипты продаж:
        {cfg['agent_scripts']}
    """

    INSTRUCTION = BASE + BUSINESS_DATA + SCRIPTS

    # Сохраняем инструкцию агента в БД
    try:
        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (business_id, agent_id, agent_instructions)
            VALUES ($1, $2, $3)
            ON CONFLICT (business_id, agent_id)
            DO UPDATE 
                SET agent_instructions = EXCLUDED.agent_instructions;
        """, params=(business_id, agent_id, INSTRUCTION), fetch=False)
    except Exception as e:
        logging.error(f"Ошибка при сохранении инструкции в БД: {e}")
        raise

    return INSTRUCTION