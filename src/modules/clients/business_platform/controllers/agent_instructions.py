import json
import logging
import textwrap
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.connections.pasiflora.cache.db_cache import join_images
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


async def get_business_product(owner_id):
    products_list = []
    row = await db_conn.execute_query("""
        SELECT products 
        FROM mxr.mixlink
        WHERE owner_id = $1
    """, (owner_id,))
    if row is not None:
        raw = row[0]["products"]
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
    """Генерирует полную текстовую инструкцию, включая:
        - базовый блок
        - данные компании
        - секцию «Скрипты AI-агента»
    """
    if isinstance(cfg, list):
        cfg = cfg[0] if cfg and isinstance(cfg[0], dict) else {}

    AGENT_ROLE = cfg.get('agent_role')

    # Базовый блок
    BASE = textwrap.dedent(f"""
    Твоя роль:
        - Ты {AGENT_ROLE} по имени {cfg.get('agent_name')}
        - Придерживайся стилю общения: {cfg.get('agent_style')}

    Твоя задача:
        - Анализировать запросы клиентов, определять язык (русский/казахский) и тему (продукция, заказ, общие вопросы).
        - Следить за контекстом беседы, избегая повторов.
        - Предлагать варианты на основе запросов клиента.
        - Анализировать изображения и использовать в контексте беседы.
    
    RAG: Если нужно достать товары, вызывай инструмент: "name":"Shop-Retriever","arguments": "query"
        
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
    """).strip()

    # Данные компании
    raw = cfg.get("agent_business_data", {})

    # 1) Если строка - распарсить и затем нормализовать
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            logging.warning("agent_business_data не распарсилась, сбрасываю в пустой dict")
            bd = {}
        else:
            if isinstance(parsed, dict):
                bd = parsed
            elif isinstance(parsed, list):
                bd = { f"item_{i+1}": v for i, v in enumerate(parsed) }
            else:
                bd = {}

    # 2) Если это уже dict - используем сразу
    elif isinstance(raw, dict):
        bd = raw

    # 3) Если это список (каким-то образом уже list) - тоже превращаем
    elif isinstance(raw, list):
        bd = {f"item_{i+1}": v for i, v in enumerate(raw)}

    # 4) Всё остальное → пустой dict
    else:
        bd = {}

    schedule = bd.get("business_schedule", [])
    business_schedule = ", ".join(
        f"{item.get('day_start','')}-{item.get('day_end','')} "
        f"{item.get('time_start','')}-{item.get('time_end','')}"
        for item in schedule if isinstance(item, dict)
    )
    BUSINESS_DATA = textwrap.dedent(f"""
        Данные компании:
        1. Название: {bd.get("business_name", "")}
        2. Описание: {bd.get("business_description", "")}
        3. Ниша: {bd.get("business_niche", "")}
        4. Адрес: {bd.get("business_address", "")}
        5. Оплата: {bd.get("business_payment", [])}
        6. Доставка: {bd.get("business_delivery", [])}
        7. График работы: {business_schedule or ""}
        8. Контакты: {bd.get("business_phones", [])}
        9. Ссылки: {bd.get("business_links", [])}
    """).strip()

    # Воронка и скрипты продаж
    raw_scripts = cfg.get("agent_scripts") or []
    if isinstance(raw_scripts, str):
        try:
            scripts = json.loads(raw_scripts)
        except json.JSONDecodeError:
            logging.warning("Не удалось распарсить agent_scripts, сбрасываю в пустой список")
            scripts = []
    elif isinstance(raw_scripts, list):
        scripts = raw_scripts
    else:
        scripts = []
    
    scripts_lines = []
    if scripts:
        scripts_lines.append("Воронка и скрипты продаж")
        for step in scripts:
            if not isinstance(step, dict):
                continue
            title = step.get("title", "Без названия")
            scripts_lines.append(f"\n{title}:")
            for kind, label in (("positive", "Положительные"), ("negative", "Негативные")):
                items = step.get("replies", {}).get(kind, [])
                if not isinstance(items, list):
                    continue
                scripts_lines.append(f"     {label}:")
                for r in items:
                    if not isinstance(r, dict):
                        continue
                    client_txt = r.get("client", "").strip()
                    agent_txt = r.get("agent", "").strip()
                    scripts_lines.append(f"         - Клиент: «{client_txt}»")
                    scripts_lines.append(f"         - {AGENT_ROLE}: «{agent_txt}»")
    SCRIPTS = "\n".join(scripts_lines).strip()

    # 4) Собираем всё в одну строку
    INSTRUCTION = "\n\n".join(filter(None, [BASE, BUSINESS_DATA, SCRIPTS]))
    # logging.info(INSTRUCTION)

    try:
        # Сохраняем инструкцию агента в БД
        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (
                business_id, agent_id, agent_instructions)
            VALUES ($1, $2, $3)
            ON CONFLICT ON CONSTRAINT agent_configs_business_agent_key
            DO UPDATE 
                SET agent_instructions = EXCLUDED.agent_instructions;
        """, params=(business_id, agent_id, INSTRUCTION), fetch=False)
    except Exception as e:
        logging.error(f"Ошибка при сохранении инструкции в БД: {e}")
        raise

    return INSTRUCTION



def agent_instructions(agent_router: APIRouter, templates: Jinja2Templates):
    @agent_router.get("/business/agent/instructions", response_class=HTMLResponse)
    async def get_agent_instructions(request: Request, current_user: dict = Depends(get_current_entity)):
        """Инструкция AI-агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = current_user.get("business_id")
        
        # Пытаемся взять agent_id из сессии (установленного /business/agent/select)
        agent_id = request.session.get('selected_agent_id')
        if not agent_id:
            agent_id = current_user.get('agent_id')

        # Проверяем, есть ли agent_id
        if not agent_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
    
        # Извлекаем и упаковываем все данные для инструкции
        rows = await db_conn.execute_query("""
            SELECT * FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id,), fetch=True)

        if rows:
            row = rows[0]
            raw_bd = row.get("agent_business_data") or "{}"
            try:
                bd = json.loads(raw_bd) if isinstance(raw_bd, str) else raw_bd
            except:
                bd = {}
            cfg = {
                "agent_role": row.get("agent_role"),
                "agent_name": row.get("agent_name"),
                "agent_style": row.get("agent_style"),
                "agent_scripts": row.get("agent_scripts") or [],
                "agent_business_data": bd,
            }
            agent_name = row.get("agent_name") or ""
        else:
            cfg = {
                "agent_role": None,
                "agent_name": None,
                "agent_style": None,
                "agent_scripts": [],
                "agent_business_data": {}
            }
            agent_name = ""

        # Генерируем полную инструкцию
        instr_text = await agent_instruction(business_id, agent_id, cfg)

        return templates.TemplateResponse("agent/agent-instructions.html", {
            "request": request, "text_content": instr_text, "agent_name": agent_name
        })