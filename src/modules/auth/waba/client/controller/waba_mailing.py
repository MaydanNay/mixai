# import os
# import re
# import io
# import json
# import logging
# import asyncio
# import pandas as pd
# from cryptography.fernet import Fernet
# from datetime import datetime, timezone
# from fastapi.templating import Jinja2Templates
# from fastapi.responses import HTMLResponse, RedirectResponse
# from fastapi import APIRouter, Cookie, Form, File, Request, UploadFile

# from src.database.db_connection import db_conn
# from src.modules.auth.waba.waba_send_message import send_whatsapp_message
# from src.modules.clients.chat.controllers.conn_manager import manager_chat
# from src.modules.auth.waba.waba_message_templates import get_message_templates

# # Настройка шифрования
# key = os.getenv("ENCRYPTION_KEY")
# if not key:
#     raise ValueError("ENCRYPTION_KEY не задан")
# cipher = Fernet(key)

# async def insert_bot_customers(
#     business_id: str, agent_id: str, service: str, access_token: str, phone_id: str,
#     customer_id: str, customer_name: str, customer_message: dict, customer_avatar: str) -> None:
#     try:
#         customer_message_json = json.dumps(customer_message, ensure_ascii=False)
#         await db_conn.execute_query('''
#             INSERT INTO bots.bot_customers(
#                 business_id, agent_id, service, access_token, phone_id, customer_id, customer_name, customer_avatar, customer_message)
#             VALUES 
#                 ($1, $2, $3, $4, $5, $6, $7, $8, $9)
#             ON CONFLICT (agent_id, customer_id) DO NOTHING;
#         ''', params=(business_id, agent_id, service, access_token, phone_id, customer_id, customer_name, customer_avatar, customer_message_json))
#     except Exception as e:
#         logging.exception(f"[insert_bot_customers] {e}")

# async def insert_bot_customer_messages(
#     business_id: str, agent_id: str, service: str, customer_id: str, customer_message: dict) -> None:
#     """Добавляет данные в таблицу bot_customer_messages"""
#     try:
#         customer_message_json = json.dumps(customer_message, ensure_ascii=False)
#         await db_conn.execute_query('''
#             INSERT INTO bots.bot_customer_messages 
#                 (business_id, agent_id, service, customer_id, customer_message)
#             VALUES 
#                 ($1, $2, $3, $4, $5::jsonb);
#         ''', params=(business_id, agent_id, service, customer_id, customer_message_json))
#     except Exception as e:
#         logging.exception(f"[insert_bot_customer_messages] {e}")

# async def get_bot_customer_messages(business_id: str, agent_id: str, customer_id: str) -> list[dict]:
#     """Извлекает данные из таблицы bot_customer_messages"""
#     try:
#         rows = await db_conn.execute_query('''
#             SELECT agent_id, customer_id, customer_message, assistant_response, created_at
#             FROM bots.bot_customer_messages
#             WHERE business_id = $1 AND agent_id = $2 AND customer_id = $3
#         ''', params=(business_id, agent_id, customer_id,), fetch=True)
#         return [dict(row) for row in rows] or []
#     except Exception as e:
#         logging.exception(f"[get_bot_customer_messages] {e}")
#         return []


# def waba_mailing(business_router: APIRouter, templates: Jinja2Templates):
#     @business_router.get("/waba/mailing", response_class=HTMLResponse)
#     async def get_waba_mailing(request: Request, waba_id: int | None = Cookie(default=None)):
#         # Получаем данные из БД
#         query = """
#             SELECT waba_access_token
#             FROM services.whatsapp_business
#             WHERE waba_id = $1
#         """
#         rows = await db_conn.execute_query(query, (waba_id,))
#         if not rows:
#             return HTMLResponse(content="WABA не найден", status_code=404)
#         enc_token = rows[0]["waba_access_token"]
#         access_token = cipher.decrypt(enc_token.encode()).decode()

#         get_templates = await get_message_templates(str(waba_id), access_token)
#         data = get_templates.get("data", [])
#         name_templates = [tpl.get("name") for tpl in data]

#         return templates.TemplateResponse("waba-mailing.html", {"request": request, "name_templates": name_templates})

#     @business_router.post("/send_bulk_message", response_class=HTMLResponse)
#     async def send_bulk_message(
#         recipients: str = Form(None),
#         phone_file: UploadFile = File(None),
#         template_name: str = Form(None),
#         waba_id: int | None = Cookie(default=None)
#     ):
#         # Получаем данные из БД
#         query = """
#             SELECT business_id, agent_id, waba_phone_number_id, waba_access_token
#             FROM services.whatsapp_business
#             WHERE waba_id = $1
#         """
#         rows = await db_conn.execute_query(query, (waba_id,))
#         if not rows:
#             return HTMLResponse(content="WABA не найден", status_code=404)
#         phone_number_id = rows[0]["waba_phone_number_id"]
#         business_id = rows[0]["business_id"]
#         agent_id = rows[0]["agent_id"]
#         enc_token = rows[0]["waba_access_token"]
#         access_token = cipher.decrypt(enc_token.encode()).decode()

#         # Получаем шаблон сообщения
#         templates = await get_message_templates(str(waba_id), access_token)
#         template_data = next((tpl for tpl in templates.get("data", []) if tpl.get("name") == template_name), None)
#         if not template_data:
#             return HTMLResponse(content="Шаблон не найден", status_code=404)
        
#         # Собираем компоненты из самого шаблона
#         raw_components = template_data.get("components", [])
#         template_components: list[dict] = []

#         # Извлекаем текст шаблона из компонента BODY
#         body_component = next((comp for comp in template_data.get("components", []) if comp.get("type") == "BODY"), None)
#         if not body_component:
#             return HTMLResponse(content="Шаблон не содержит текстовой части", status_code=400)
#         template_text = body_component.get("text", "")
#         attachments = []

#         # Список для всех получателей
#         recipients_list = []

#         # Обработка файла, если он загружен
#         if phone_file is not None and phone_file.filename:
#             try:
#                 file_content = await phone_file.read()
#                 if not file_content:
#                     return HTMLResponse(content="Загруженный файл пуст", status_code=400)
#                 file_stream = io.BytesIO(file_content)
#                 file_extension = phone_file.filename.split('.')[-1].lower()
#                 if file_extension == 'xlsx':
#                     engine = 'openpyxl'
#                 elif file_extension == 'xls':
#                     engine = 'xlrd'
#                 else:
#                     return HTMLResponse(content="Неподдерживаемый формат файла. Поддерживаются только .xlsx и .xls", status_code=400)
#                 df = pd.read_excel(file_stream, engine=engine)
#                 if 'phone' not in df.columns:
#                     return HTMLResponse(content="В файле отсутствует колонка 'phone'", status_code=400)
#                 recipients_list.extend(df['phone'].astype(str).tolist())
#             except Exception as e:
#                 return HTMLResponse(content=f"Ошибка при чтении файла: {e}", status_code=400)

#         # Обработка номеров из textarea, если они есть
#         if recipients:
#             recipients_list.extend([r.strip() for r in re.split(r'[,\s]+', recipients) if r.strip()])

#         # Если нет ни одного получателя
#         if not recipients_list:
#             return HTMLResponse(content="Не указаны получатели", status_code=400)

#         # Валидация и нормализация номеров
#         valid_recipients = []
#         for recipient in recipients_list:
#             cleaned = recipient.strip()
#             if cleaned.startswith('+'):
#                 digits = ''.join(filter(str.isdigit, cleaned[1:]))
#                 cleaned = '+' + digits
#             else:
#                 digits = ''.join(filter(str.isdigit, cleaned))
#                 cleaned = '+' + digits
#             if digits:
#                 valid_recipients.append(cleaned)
#             else:
#                 logging.warning(f"Некорректный номер: {recipient}")

#         # Удаляем дубликаты
#         valid_recipients = list(set(valid_recipients))

#         # Если нет валидных номеров
#         if not valid_recipients:
#             return HTMLResponse(content="Нет валидных номеров для отправки", status_code=400)

#         # Подготовка компонентов шаблона
#         template_components = []

#         # Отправляем сообщения пакетами
#         batch_size = 10
#         for i in range(0, len(valid_recipients), batch_size):
#             batch = valid_recipients[i:i + batch_size]
#             tasks = [
#                 send_whatsapp_message(
#                     access_token=access_token,
#                     phone_number_id=str(phone_number_id),
#                     recipient=recipient,
#                     template_name=template_name,
#                     template_components=template_components
#                 ) for recipient in batch
#             ]
#             results = await asyncio.gather(*tasks)

#             # Сохраняем данные в БД
#             for recipient, result in zip(batch, results):
#                 if not isinstance(result, dict):
#                     logging.error(f"send_whatsapp_message вернуло не dict для {recipient}: {result!r}")
#                     continue
#                 if result.get("success"):
#                     # Формируем сообщение для сохранения
#                     business_message = {
#                         "role": "business",
#                         "content": template_text,
#                         "attachments": attachments
#                     }
#                     # Сохраняем в bot_customer_messages
#                     await insert_bot_customer_messages(
#                         business_id=business_id,
#                         agent_id=agent_id,
#                         service="whatsapp_business_account",
#                         customer_id=recipient,
#                         customer_message=business_message
#                     )
                    # # Обновляем последнее сообщение в bot_customers
                    # business_message_json = json.dumps(business_message, ensure_ascii=False)
                    # await db_conn.execute_query('''
                    #     UPDATE bots.bot_customers
                    #     SET business_response = $1,
                    #         updated_at = CURRENT_TIMESTAMP
                    #     WHERE agent_id = $2 AND customer_id = $3
                    # ''', params=(business_message_json, agent_id, recipient))

                    # msgs = await get_bot_customer_messages(business_id, agent_id, recipient)
                    # created_at = msgs[0]["created_at"].isoformat() if msgs else datetime.now(timezone.utc).isoformat()

#                     # Формируем данные для отправки websocket
#                     message_data = {
#                         "type": "new_message",
#                         "business_id": business_id,
#                         "customer_id": recipient,
#                         "message": {
#                             "role": "business",
#                             "text_response": template_text,
#                             "attachments": attachments,
#                             "created_at": created_at
#                         }
#                     }
#                     await manager_chat.send_personal_message(message_data, agent_id)
#                 else:
#                     logging.error(f"Ошибка отправки сообщения для {recipient}: {result.get('error')}")
#             await asyncio.sleep(1)

#         return RedirectResponse("/business/waba", status_code=303)












import os
import re
import io
import json
import logging
import asyncio
import pandas as pd
from cryptography.fernet import Fernet
from datetime import datetime, timezone
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Form, File, Request, UploadFile

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.modules.auth.waba.waba_send_message import send_whatsapp_message
from src.modules.clients.chat.controllers.conn_manager import manager_chat
from src.modules.auth.waba.waba_message_templates import get_message_templates

# Настройка шифрования
key = os.getenv("ENCRYPTION_KEY")
if not key:
    raise ValueError("ENCRYPTION_KEY не задан")
cipher = Fernet(key)

async def insert_bot_customers(
    business_id: str, agent_id: str, service: str, access_token: str, phone_id: str,
    customer_id: str, customer_name: str, customer_message: dict, customer_avatar: str) -> None:
    try:
        customer_message_json = json.dumps(customer_message, ensure_ascii=False)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                business_id, agent_id, service, access_token, phone_id, customer_id, customer_name, customer_avatar, customer_message)
            VALUES 
                ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            ON CONFLICT (agent_id, customer_id) DO NOTHING;
        ''', params=(business_id, agent_id, service, access_token, phone_id, customer_id, customer_name, customer_avatar, customer_message_json))
    except Exception as e:
        logging.exception(f"[insert_bot_customers] {e}")

async def insert_bot_customer_messages(
    business_id: str, agent_id: str, service: str, customer_id: str, customer_message: dict) -> None:
    """Добавляет данные в таблицу bot_customer_messages"""
    try:
        customer_message_json = json.dumps(customer_message, ensure_ascii=False)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customer_messages 
                (business_id, agent_id, service, customer_id, customer_message)
            VALUES 
                ($1, $2, $3, $4, $5::jsonb);
        ''', params=(business_id, agent_id, service, customer_id, customer_message_json))
    except Exception as e:
        logging.exception(f"[insert_bot_customer_messages] {e}")

# async def get_bot_customer_messages(business_id: str, agent_id: str, customer_id: str) -> list[dict]:
#     """Извлекает данные из таблицы bot_customer_messages"""
#     try:
#         rows = await db_conn.execute_query('''
#             SELECT agent_id, customer_id, customer_message, assistant_response, created_at
#             FROM bots.bot_customer_messages
#             WHERE business_id = $1 AND agent_id = $2 AND customer_id = $3
#         ''', params=(business_id, agent_id, customer_id,), fetch=True)
#         return [dict(row) for row in rows] or []
#     except Exception as e:
#         logging.exception(f"[get_bot_customer_messages] {e}")
#         return []

async def get_bot_customer_messages(business_id: str, agent_id: str, customer_id: str) -> list[dict]:
    """Извлекает данные из таблицы bot_customer_messages"""
    try:
        rows = await db_conn.execute_query('''
            SELECT created_at
            FROM bots.bot_customer_messages
            WHERE business_id = $1 AND agent_id = $2 AND customer_id = $3
            ORDER BY created_at DESC
            LIMIT 1
        ''', params=(business_id, agent_id, customer_id,), fetch=True)
        return [dict(row) for row in rows] or []
    except Exception as e:
        logging.exception(f"[get_bot_customer_messages] {e}")
        return []

async def save_db(
    business_id: str, agent_id: str, business_name: str, service: str,
    access_token: str, phone_id: str, customer_id: str = None, customer_name: str = None,
    customer_message: dict = None, customer_avatar: str = ''
):
    try:
        await bot_db.insert_bots(agent_id, business_name, service)
        await insert_bot_customers(
            business_id, agent_id, service, access_token, phone_id,
            customer_id, customer_name, customer_message, customer_avatar
        )
        await insert_bot_customer_messages(
            business_id, agent_id, service, customer_id, customer_message
        )
        
        # Обновляем последнее сообщение в bots.bot_customers
        customer_message_json = json.dumps(customer_message, ensure_ascii=False)
        await db_conn.execute_query('''
            UPDATE bots.bot_customers
            SET customer_message = $1,
                updated_at = CURRENT_TIMESTAMP
            WHERE agent_id = $2 AND customer_id = $3
        ''', params=(customer_message_json, agent_id, customer_id))

        msgs = await get_bot_customer_messages(business_id, agent_id, customer_id)
        if msgs:
            created_at = msgs[0]["created_at"].isoformat()

        # Формируем данные для отправки websocket
        message_data = {
            "type": "new_message",
            "business_id": business_id,
            "customer_id": customer_id,
            "message": {
                "role": "business",
                "text_response": customer_message["content"],
                "attachments": customer_message["attachments"],
                "created_at": created_at
            }
        }
        await manager_chat.send_personal_message(message_data, agent_id)
    except Exception as bg_task_err:
        logging.error(f"[save_db] {bg_task_err}")




def waba_mailing(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/waba/mailing", response_class=HTMLResponse)
    async def get_waba_mailing(request: Request, waba_id: int | None = Cookie(default=None)):
        query = """
            SELECT business_name, waba_access_token, 
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        rows = await db_conn.execute_query(query, (waba_id,))
        if not rows:
            return HTMLResponse(content="WABA не найден", status_code=404)

        enc_token = rows[0]["waba_access_token"]
        access_token = cipher.decrypt(enc_token.encode()).decode()

        user_templates = await get_message_templates(str(waba_id), access_token)
        data = user_templates.get("data", [])
        name_templates = [tpl["name"] for tpl in data]

        return templates.TemplateResponse(
            "waba-mailing.html",
            {"request": request, "name_templates": name_templates}
        )

    @business_router.post("/send_bulk_message", response_class=HTMLResponse)
    async def send_bulk_message(
        recipients: str = Form(None),
        phone_file: UploadFile = File(None),
        template_name: str = Form(None),
        waba_id: int | None = Cookie(default=None)
    ):
        # 1) Достать из БД access_token и т.д.
        rows = await db_conn.execute_query("""
            SELECT business_id, business_name, agent_id, waba_phone_number_id, waba_phone_number, waba_access_token
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """, (waba_id,))
        if not rows:
            return HTMLResponse(content="WABA не найден", status_code=404)

        phone_number_id = rows[0]["waba_phone_number_id"]
        business_id = rows[0]["business_id"]
        agent_id = rows[0]["agent_id"]
        enc_token = rows[0]["waba_access_token"]
        access_token = cipher.decrypt(enc_token.encode()).decode()
        business_name = rows[0]["business_name"]
        waba_phone_number = rows[0]["waba_phone_number"]
        
        # 2) Получить метаданные шаблона
        user_templates = await get_message_templates(str(waba_id), access_token)
        template_data = next(
            (tpl for tpl in user_templates.get("data", []) if tpl["name"] == template_name), None
        )
        if not template_data:
            return HTMLResponse(content="Шаблон не найден", status_code=404)

        # 3) Извлечь текст BODY (для сохранения в БД и WS)
        body_comp = next((c for c in template_data["components"] if c["type"] == "BODY"), None)
        if not body_comp:
            return HTMLResponse(content="Шаблон не содержит BODY", status_code=400)
        template_text = body_comp["text"]

        # 4) Собрать template_components в точности под API
        template_components: list[dict] = []
        for comp in template_data["components"]:
            t = comp["type"]
            if t == "HEADER" and comp.get("format") == "IMAGE":
                handle = comp["example"]["header_handle"][0]
                template_components.append({
                    "type": "header",
                    "parameters": [
                        { "type": "image", "image": { "link": handle } }
                    ]
                })
            elif t == "HEADER" and comp.get("format") == "TEXT":
                template_components.append({
                    "type": "header",
                    "parameters": [
                        { "type": "text", "text": comp.get("text", "") }
                    ]
                })
            elif t == "BODY":
                template_components.append({
                    "type": "body",
                    "parameters": []
                })
            elif t == "FOOTER":
                template_components.append({
                    "type": "footer",
                    "parameters": []
                })
            elif t == "BUTTONS":
                # для каждого btn нужно свой entry
                for idx, btn in enumerate(comp.get("buttons", [])):
                    sub = btn["type"].lower()  # quick_reply, url, phone_number
                    template_components.append({
                        "type": "button",
                        "sub_type": sub,
                        "index": idx,
                        "parameters": []
                    })

        # 5) Собрать список телефонов
        recipients_list: list[str] = []
        if phone_file and phone_file.filename:
            try:
                data = await phone_file.read()
                stream = io.BytesIO(data)
                ext = phone_file.filename.rsplit(".", 1)[-1].lower()
                engine = "openpyxl" if ext == "xlsx" else "xlrd"
                df = pd.read_excel(stream, engine=engine)
                if "phone" not in df.columns:
                    return HTMLResponse("Нет колонки 'phone'", status_code=400)
                recipients_list += df["phone"].astype(str).tolist()
            except Exception as e:
                return HTMLResponse(f"Ошибка чтения файла: {e}", status_code=400)

        if recipients:
            recipients_list += re.split(r"[,\s]+", recipients.strip())

        if not recipients_list:
            return HTMLResponse("Не указаны получатели", status_code=400)

        # 6) Нормализовать + валидировать номера
        norm: set[str] = set()
        for r in recipients_list:
            digits = re.sub(r"\D", "", r)
            if not digits:
                logging.warning(f"Некорректный номер '{r}'")
                continue
            norm.add("+" + digits)
        if not norm:
            return HTMLResponse("Нет валидных номеров", status_code=400)
        valid_recipients = list(norm)

        # 7) Пакетная отправка
        batch_size = 10
        for i in range(0, len(valid_recipients), batch_size):
            batch = valid_recipients[i : i + batch_size]
            tasks = [
                send_whatsapp_message(
                    access_token=access_token,
                    phone_number_id=str(phone_number_id),
                    recipient=rcp,
                    template_name=template_name,
                    template_components=template_components
                )
                for rcp in batch
            ]
            results = await asyncio.gather(*tasks)

            for rcp, res in zip(batch, results):
                if not isinstance(res, dict):
                    logging.error(f"send_whatsapp_message вернул не dict для {rcp}: {res!r}")
                    continue
                if res.get("success"):
                    biz = {
                        "role": "business",
                        "content": template_text,
                        "attachments": []
                    }

                    service = "whatsapp_business_account"
                    
                    logging.info(f"rcp: {rcp}")

                    # Сохраняем данные в БД
                    asyncio.create_task(save_db(
                        business_id=business_id, 
                        agent_id=agent_id, 
                        business_name=business_name,
                        service=service, 
                        access_token=enc_token, 
                        phone_id=phone_number_id, 
                        customer_id=rcp, 
                        customer_name=rcp, 
                        customer_message=biz, 
                        customer_avatar=''
                    ))

                    # обновим дату для WS
                    db_time = await get_bot_customer_messages(business_id, agent_id, rcp)
                    created_at = (
                        db_time[0]["created_at"].isoformat()
                        if db_time else datetime.now(timezone.utc).isoformat()
                    )

                    # пушим в WS
                    msg = {
                        "type": "new_message",
                        "business_id": business_id,
                        "customer_id": rcp,
                        "message": {
                            "role": "business",
                            "text_response": template_text,
                            "attachments": [],
                            "created_at": created_at
                        }
                    }
                    await manager_chat.send_personal_message(msg, agent_id)
                else:
                    logging.error(f"Ошибка отправки {rcp}: {res.get('error')}")
            await asyncio.sleep(1)

        return RedirectResponse("/business/waba", status_code=303)
