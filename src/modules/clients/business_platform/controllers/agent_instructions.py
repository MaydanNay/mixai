import textwrap
import uuid
import json
import logging
import markdown
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, HTTPException, Path
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.connections.pasiflora.cache.db_cache import join_images
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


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

    BASE = textwrap.dedent(f"""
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
    """)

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

    BUSINESS_DATA = textwrap.dedent(f"""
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
    """)

    SCRIPTS = textwrap.dedent(f"""
        Воронка и скрипты продаж:
        {cfg['agent_scripts']}
    """)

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



def agent_instructions(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/agent/instructions", response_class=HTMLResponse)
    async def get_agent_instructions(request: Request, current_user: dict = Depends(get_current_entity)):
        """Инструкция AI-агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)

        rows = await db_conn.execute_query("""
            SELECT * FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id,), fetch=True)
        if not rows:
            cfg = {
                "agent_role": None,
                "agent_name": None,
                "agent_style": None,
                "agent_scripts": [],
                "agent_business_data": {}
            }
            instr_text = await agent_instruction(business_id, agent_id, cfg)
            await db_conn.execute_query("""
                INSERT INTO bots.agent_configs (
                    business_id, agent_id, agent_instructions)
                VALUES ($1, $2, $3)
            """, params=(business_id, agent_id, instr_text), fetch=False)
            scripts = []
        else:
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
            instr_text = await agent_instruction(business_id, agent_id, cfg)
            await db_conn.execute_query("""
                UPDATE bots.agent_configs
                    SET agent_instructions = $3
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id, instr_text), fetch=False)

            # Вытаскиваем скрипты
            raw_scripts = row.get("agent_scripts") or []
            if isinstance(raw_scripts, str):
                try:
                    scripts = json.loads(raw_scripts)
                except Exception:
                    scripts = []
            else:
                scripts = raw_scripts
                
        sections = []

        # 1) Общая инструкция от agent_instruction (plain-text markdown)
        instr_md = instr_text.strip()
        if instr_md:
            sections.append(instr_md)

        # 2) Бизнес-данные
        bd = cfg.get("agent_business_data") or {}
        if isinstance(bd, list):
            bd = {f"item_{i}": v for i,v in enumerate(bd, start=1)}
        if bd:
            business_md = ["## Данные компании:"]
            for key, val in bd.items():
                # приводим list к строке через запятую, dict — к JSON
                if isinstance(val, list):
                    display = ", ".join(str(x) for x in val)
                elif isinstance(val, dict):
                    display = json.dumps(val, ensure_ascii=False)
                else:
                    display = str(val)
                business_md.append(f"- **{key}:** {display}")
            sections.append("\n".join(business_md))

        # 3) Скрипты AI-агента
        if scripts:
            scripts_md_lines = ["## Скрипты AI-агента"]
            for step in scripts:
                title = step.get("title", "Без названия")
                scripts_md_lines.append(f"### {title}")
                for kind, label in (("positive", "Позитивные"), ("negative", "Негативные")):
                    items = step.get("replies", {}).get(kind, [])
                    if not items:
                        continue
                    scripts_md_lines.append(f"- **{label} ответы:**")
                    for r in items:
                        a = r.get("agent", "").strip()
                        c = r.get("client", "").strip()
                        scripts_md_lines.append(f"  - *Агент:* «{a}»  \n    *Клиент:* «{c}»")
            sections.append("\n".join(scripts_md_lines))

        # 4) Собираем всё вместе
        full_text = "\n\n".join(sections)

        # Превращаем Markdown в HTML
        full_text = textwrap.dedent(full_text).strip()
        full_html = markdown.markdown(full_text, extensions=["fenced_code", "nl2br"])
        logging.info(full_text)

        return templates.TemplateResponse("agent/agent-instructions.html", {
            "request": request, "html_content": full_html
        })