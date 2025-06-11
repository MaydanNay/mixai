import os
import json
import hmac
import hashlib
import logging
from cryptography.fernet import Fernet
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query, Header

from src.database.db_queries_bot import bot_db
from src.database.db_connection import db_conn
from src.modules.bots.handler.handler_instagram import handler_instagram
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback
from src.modules.auth.instagram.fetch_instagram.fetch_instagram_profile import fetch_instagram_profile, get_instagram_profile, get_instagram_media

# Глобальный словарь для хранения экземпляров обработчиков по agent_id
_bot_handlers = {}

# Секретный токен, используемый как verify_token для Instagram webhook
VERIFY_TOKEN = os.getenv('VERIFY_TOKEN')
INSTAGRAM_APP_SECRET = os.getenv('INSTAGRAM_APP_SECRET')
INSTAGRAM_ACCESS_TOKEN = os.getenv('INSTAGRAM_ACCESS_TOKEN') 

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

async def get_bot_handler(agent_id: str, access_token: str, channel: str, agent_name: str = None) -> UserMessageHandler:
    if agent_id not in _bot_handlers:
        handler = UserMessageHandler(agent_id, process_callback=process_callback, access_token=access_token, channel=channel, agent_name=agent_name)
        await handler.start()
        _bot_handlers[agent_id] = handler
    return _bot_handlers[agent_id]

async def save_db(business_account_id, business_name, service, customer_id, customer_name):
    try:
        await bot_db.insert_bots(business_account_id, business_name, service)
        await bot_db.insert_bot_customers(business_account_id, customer_id, customer_name)
    except Exception as bg_task_err:
        logging.error(f"Ошибка сохранения данных пользователя: {bg_task_err}")

def verify_signature(raw_body: bytes, sig_header: str) -> bool:
    """Проверяет HMAC-SHA256 подпись."""
    if not sig_header:
        return False
    try:
        received = sig_header.split('=', 1)[-1]
    except IndexError:
        return False
    computed = hmac.new(INSTAGRAM_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(received, computed)

async def update_webhook_instagram_id(business_name: str, webhook_id: str):
    """Обновляет данные Instagram в БД."""
    query = """
        UPDATE services.instagram_business
        SET webhook_instagram_id = $1, updated_at = CURRENT_TIMESTAMP
        WHERE business_name = $2;
    """
    await db_conn.execute_query(query, (webhook_id, business_name))

def webhook_instagram(private_router: APIRouter):
    @private_router.get('/instagram/webhook')
    async def verify_webhook(
        hub_mode: str  = Query(..., alias='hub.mode'),
        hub_challenge: str = Query(..., alias='hub.challenge'),
        hub_token: str = Query(..., alias='hub.verify_token')
    ):
        if hub_mode == 'subscribe' and hub_token == VERIFY_TOKEN:
            return PlainTextResponse(hub_challenge, status_code=200)
        return PlainTextResponse('Verification token mismatch', status_code=403)

    @private_router.post('/instagram/webhook')
    async def handle_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_hub_signature_256: str = Header(None)
    ):
        raw_body = await request.body()
        
        # Проверяем подпись
        if not verify_signature(raw_body, x_hub_signature_256):
            logging.warning('Неверная подпись X-Hub-Signature-256')
            return JSONResponse(status_code=403, content={"status": "error", "message": "Invalid signature"})

        data = json.loads(raw_body)

        # Базовая проверка структуры для Instagram API
        if "object" not in data or "entry" not in data:
            logging.error("Некорректный формат данных: отсутствуют 'object' или 'entry'")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Некорректный формат данных"})

        # Определяем канал связи 
        service = data.get("object")

        # Обрабатываем каждую запись
        for entry in data['entry']:
            business_account_id = entry.get('id')
            for msg_event in entry.get('messaging', []):
                sender_id = msg_event.get('sender', {}).get('id')
                message = msg_event.get('message')

                # Обработка входящих сообщений
                if message:
                    profile_user = await get_instagram_profile(INSTAGRAM_ACCESS_TOKEN, business_account_id)
                    # logging.info(f"[instagram_webhook] profile_user: {json.dumps(profile_user, indent=4, ensure_ascii=False)}\n\n")

                    username = profile_user.get("username")
                    user_agent_id = profile_user.get("id")
                    if not user_agent_id:
                        logging.error(f"Не удалось получить user_agent_id для business_account_id={business_account_id}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Не удалось получить ID агента"})
                    
                    # Эхо-сообщение
                    if message.get('is_echo'):
                        if username:
                            background_tasks.add_task(
                                update_webhook_instagram_id,
                                username,
                                business_account_id)
                        continue

                    logging.info(f"Данные из Instagram: {json.dumps(data, indent=4, ensure_ascii=False)}\n\n")

                    # Извлечение текста и вложений
                    text_body = message.get('text')
                    attachments = message.get('attachments', [])

                    # Выполняем запрос — ожидаем, что вернётся либо кортеж (agent_id, encrypted_token),
                    rows = await db_conn.execute_query("""
                        SELECT business_id, agent_id, instagram_access_token 
                        FROM services.instagram_business 
                        WHERE auth_instagram_id = $1
                    """, (user_agent_id,))

                    # rows теперь список Record
                    if not rows:
                        logging.error(f"No record for auth_instagram_id={user_agent_id}")
                        return JSONResponse(status_code=404, content={"status":"error","message":"No token found"})

                    record = rows[0]
                    business_id = record["business_id"]
                    agent_id = record["agent_id"]
                    encrypted_token = record["instagram_access_token"]
                    logging.info(f"[instagram_webhook] agent_id: {agent_id}")

                    # Если как строка, то сначала в байты:
                    business_access_token = cipher.decrypt(encrypted_token.encode()).decode()

                    # Получаем информацию о пользователе
                    profile_customer = await fetch_instagram_profile(business_access_token, sender_id)
                    customer_name = profile_customer.get('name')
                    customer_username = profile_customer.get('username')
                    customer_avatar = profile_customer.get('profile_pic')
                    customer_follower_count = profile_customer.get('follower_count')
                    # logging.info(f"[fetch_instagram_profile] profile_customer: {json.dumps(profile_customer, indent=4, ensure_ascii=False)}\n\n")

                    try:
                        audio, img_url, share_url, story_url, reply_id = await handler_instagram(
                            sender_id, attachments, message.get('reply_to', {}))
                    except Exception as e:
                        logging.error(f"Handler error: {e}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Handler error"})

                    # Сохраняем данные в БД
                    background_tasks.add_task(
                        save_db,
                        business_account_id,
                        customer_username,
                        service,
                        sender_id,
                        customer_name
                    )

                    # # Передаём сообщение в пакет обработчику диалога отдельно для ForYouFlowera
                    # if business_account_id == "17841469658549096":
                    #     try:
                    #         bot_handler = await get_bot_handler(
                    #             agent_id=business_account_id, access_token=INSTAGRAM_ACCESS_TOKEN, channel=service, agent_name="foryouflowers")
                    #         await bot_handler.add_message(
                    #             sender_id, text_body, audio, img_url, share_url, story_url, reply_id)
                    #         break
                    #     except Exception as add_msg_err:
                    #         logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
                    #         return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})
                    
                    # Передаём сообщение в пакет обработчику диалога
                    try:
                        bot_handler = await get_bot_handler(
                            agent_id=agent_id, access_token=business_access_token, channel=service)
                        await bot_handler.add_message(
                            sender_id, text_body, audio, img_url, share_url, story_url, reply_id)
                    except Exception as add_msg_err:
                        logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})
        return JSONResponse(status_code=200, content={"status": "success", "message": "Сообщение добавлено в пакет"})
