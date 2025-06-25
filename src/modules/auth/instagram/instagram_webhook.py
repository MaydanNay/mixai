import os
import json
import hmac
import asyncio
import hashlib
import logging
from typing import Any
from cryptography.fernet import Fernet
from datetime import datetime, timezone
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query, Header

from src.database.db_queries_bot import bot_db
from src.database.db_connection import db_conn
from src.modules.bots.handler.handler_instagram import handler_instagram
from src.modules.clients.chat.controllers.conn_manager import manager_chat
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback
from src.modules.auth.instagram.fetch_instagram.fetch_instagram_profile import fetch_instagram_profile, get_instagram_profile, get_instagram_media

# Секретный токен, используемый как verify_token для Instagram webhook
VERIFY_TOKEN = os.getenv('VERIFY_TOKEN')
INSTAGRAM_APP_SECRET = os.getenv('INSTAGRAM_APP_SECRET')
INSTAGRAM_ACCESS_TOKEN = os.getenv('INSTAGRAM_ACCESS_TOKEN') 

# Настройка шифрования
key = os.getenv("ENCRYPTION_KEY")
if not key:
    raise ValueError("ENCRYPTION_KEY не задан")
cipher = Fernet(key)

# Глобальный словарь для хранения экземпляров обработчиков по agent_id
_bot_handlers = {}

from contextvars import ContextVar
bot_handlers: ContextVar[dict] = ContextVar('bot_handlers', default={})

def verify_signature(raw_body: bytes, sig_header: str) -> bool:
    """Проверяет HMAC-SHA256 подпись"""
    if not sig_header:
        return False
    received = sig_header.split('=', 1)[-1]
    expected = hmac.new(INSTAGRAM_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(received, expected)

async def get_bot_handler(agent_id: str, access_token: str, channel: str, agent_name: str = None) -> UserMessageHandler:
    if agent_id not in _bot_handlers:
        handler = UserMessageHandler(
            agent_id, 
            process_callback=process_callback, 
            access_token=access_token, 
            channel=channel, 
            agent_name=agent_name
        )
        await handler.start()
        _bot_handlers[agent_id] = handler
    return _bot_handlers[agent_id]

async def cleanup_bot_handlers():
    global _bot_handlers
    for agent_id in list(_bot_handlers.keys()):
        if not _bot_handlers[agent_id].is_active():
            del _bot_handlers[agent_id]

async def periodic_cleanup():
    while True:
        await cleanup_bot_handlers()
        await asyncio.sleep(3600)  # Каждые 60 минут
asyncio.create_task(periodic_cleanup())

async def insert_bot_customers(
    business_id: str, agent_id: str, service: str, access_token: str, phone_id: str,
    customer_id: str, customer_name: str, customer_message: dict, customer_avatar: str) -> None:
    try:
        customer_message_json = json.dumps(customer_message, ensure_ascii=False)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                business_id, agent_id, service, access_token, phone_id, customer_id, customer_name, customer_avatar, customer_message)
            VALUES 
                ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb)
            ON CONFLICT (agent_id, customer_id) DO UPDATE
            SET customer_name = EXCLUDED.customer_name,
                customer_avatar = EXCLUDED.customer_avatar,
                customer_message = EXCLUDED.customer_message,
                updated_at = CURRENT_TIMESTAMP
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

async def get_bot_customer_messages(business_id: str, agent_id: str, customer_id: str) -> list[dict]:
    """Извлекает данные из таблицы bot_customer_messages"""
    try:
        rows = await db_conn.execute_query('''
            SELECT agent_id, customer_id, customer_message, assistant_response, created_at
            FROM bots.bot_customer_messages
            WHERE business_id = $1 AND agent_id = $2 AND customer_id = $3
        ''', params=(business_id, agent_id, customer_id,), fetch=True)
        return [dict(row) for row in rows] or []
    except Exception as e:
        logging.exception(f"Ошибка при добавлении сообщения пользователя: {e}")


async def save_db(
    business_id: str, agent_id: str, business_name: str, service: str,
    access_token: str, phone_id: str=None, customer_id: str=None, customer_name: str=None,
    customer_message: dict=None, customer_avatar: str=None
):
    try:
        # await bot_db.insert_bots(agent_id, business_name, service)
        # await insert_bot_customers(
        #     business_id, agent_id, service, access_token, phone_id,
        #     customer_id, customer_name, customer_message, customer_avatar
        # )
        # await insert_bot_customer_messages(
        #     business_id, agent_id, service, customer_id, customer_message
        # )
        await asyncio.gather(
            bot_db.insert_bots(agent_id, business_name, service),
            insert_bot_customers(
                business_id, agent_id, service, access_token, phone_id,
                customer_id, customer_name, customer_message, customer_avatar
            ),
            insert_bot_customer_messages(
                business_id, agent_id, service, customer_id, customer_message
            )
        )
        # Обновляем последнее сообщение в bots.bot_customers
        customer_message_json = json.dumps(customer_message, ensure_ascii=False)
        await db_conn.execute_query('''
            UPDATE bots.bot_customers
            SET customer_message = $1,
                updated_at = CURRENT_TIMESTAMP
            WHERE agent_id = $2 AND customer_id = $3
        ''', params=(customer_message_json, agent_id, customer_id))

        # msgs = await get_bot_customer_messages(business_id, agent_id, customer_id)
        # created_at = datetime.now(timezone.utc).isoformat()
        # if msgs:
        #     created_at = msgs[-1]["created_at"].isoformat()

        # ws_attachments = [ att["payload"]["url"] for att in attachments_out if att["type"] == "audio" ]

        # # Формируем данные для отправки websocket
        # message_data = {
        #     "type": "new_message",
        #     "business_id": business_id,
        #     "customer_id": customer_id,
        #     "message": {
        #         "role": "customer",
        #         "text_response": customer_message["content"],
        #         "attachments": ws_attachments,
        #         "created_at": created_at
        #     }
        # }
        # await manager_chat.send_personal_message(message_data, agent_id)
    except Exception as bg_task_err:
        logging.error(f"[save_db] {bg_task_err}")

async def process_insta_event(data: dict[str, Any]):
    try:
        # Определяем канал связи 
        service = data.get("object")

        # Обрабатываем каждую запись
        for entry in data['entry']:
            for msg_event in entry.get('messaging', []):
                message = msg_event.get('message')
                if message:
                    # Глушим эхо-сообщение
                    if message.get('is_echo'):
                        continue

                    logging.info(f"Данные из Instagram: {json.dumps(data, indent=4, ensure_ascii=False)}\n\n")

                    business_account_id = entry.get('id')
                    sender_id = msg_event.get('sender', {}).get('id')

                    profile_user = await get_instagram_profile(INSTAGRAM_ACCESS_TOKEN, business_account_id)
                    user_agent_id = profile_user.get("id")
                    if not user_agent_id:
                        logging.error(f"Не удалось получить user_agent_id для business_account_id={business_account_id}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Не удалось получить ID агента"})

                    # Извлекаем текст и вложения
                    text_body = message.get('text')
                    attachments = message.get('attachments', [])

                    # Извлекаем данные из БД
                    rows = await db_conn.execute_query("""
                        SELECT business_id, agent_id, instagram_access_token 
                        FROM services.instagram_business 
                        WHERE auth_instagram_id = $1
                    """, (user_agent_id,))
                    if not rows:
                        logging.error(f"No record for auth_instagram_id={user_agent_id}")
                        return JSONResponse(status_code=404, content={"status":"error","message":"No token found"})

                    record = rows[0]
                    business_id = record["business_id"]
                    agent_id = record["agent_id"]
                    encrypted_token = record["instagram_access_token"]

                    # Если как строка, то сначала в байты:
                    instagram_access_token = cipher.decrypt(encrypted_token.encode()).decode()

                    # Получаем информацию о пользователе
                    profile_customer = await fetch_instagram_profile(instagram_access_token, sender_id)
                    customer_name = profile_customer.get('name')
                    customer_username = profile_customer.get('username')
                    customer_avatar = profile_customer.get('profile_pic')
                    customer_follower_count = profile_customer.get('follower_count')
                    # logging.info(f"[fetch_instagram_profile] profile_customer: {json.dumps(profile_customer, indent=4, ensure_ascii=False)}\n\n")

                    try:
                        result = await handler_instagram(sender_id, attachments, message.get('reply_to', {}))
                        audio_url = result["audio_url"]
                        audio_transcription = result["audio_transcription"]
                        image_url = result["image_url"]
                        share_url = result["share_url"]
                        story_url = result["story_url"]
                        reply_id = result["reply_id"]
                    except Exception as e:
                        logging.error(f"Handler error: {e}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Handler error"})
                    
                    # всегда заводим новое поле attachments_out
                    attachments_out: list[dict] = []

                    # если в исходных attachments был аудио-пойнтер — берем URL напрямую
                    for att in attachments:
                        if audio_url:
                            attachments_out.append({
                                "type": "audio",
                                "payload": { "url": audio_url }
                            })
                        # образец для картинки
                        if image_url:
                            attachments_out.append({
                                "type": "image",
                                "payload": { "url": image_url }
                            })

                    customer_message = {
                        "role": "customer",
                        "content": text_body,
                        "attachments": attachments_out
                    }
                        
                    # Обновляем 'content' в зависимости от типа сообщения
                    if audio_transcription:
                        customer_message['content'] = audio_transcription
                    elif image_url:
                        customer_message['content'] = [{"type": "image_url", "image_url": {"url": image_url}}]
                    elif share_url:
                        customer_message['content'] = f"Поделился постом: {share_url}"
                    elif story_url:
                        customer_message['content'] = f"Поделился историей: {story_url}"
                    else:
                        customer_message['content'] = text_body or ""

                    # Сохраняем данные в БД
                    asyncio.create_task(save_db(
                        business_id=business_id, 
                        agent_id=agent_id, 
                        business_name=customer_username,
                        service=service, 
                        access_token=encrypted_token, 
                        customer_id=sender_id, 
                        customer_name=customer_name, 
                        customer_message=customer_message, 
                        customer_avatar=customer_avatar
                    ))

                    msgs = await get_bot_customer_messages(business_id, agent_id, sender_id)
                    created_at = datetime.now(timezone.utc).isoformat()
                    if msgs:
                        created_at = msgs[-1]["created_at"].isoformat()

                    # ws_attachments = [ att["payload"]["url"] for att in attachments_out if att["type"] == "audio" ]
                    ws_attachments = [
                        {"type": att["type"], "url": att["payload"]["url"]}
                        for att in attachments_out
                        if att["type"] in ["audio", "image", "video"]
                    ]
                    logging.info(ws_attachments)

                    # Формируем данные для отправки websocket
                    message_data = {
                        "type": "new_message",
                        "business_id": business_id,
                        "customer_id": sender_id,
                        "message": {
                            "role": "customer",
                            "text_response": customer_message["content"],
                            "attachments": ws_attachments,
                            "created_at": created_at
                        }
                    }
                    await manager_chat.send_personal_message(message_data, agent_id)

                    # Проверка режима "ручного ответа"
                    bot_handler = await get_bot_handler(agent_id, instagram_access_token, "instagram")
                    if await bot_handler.is_manual_response(sender_id):
                        continue

                    encrypted_token = cipher.encrypt(instagram_access_token.encode()).decode()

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
                            agent_id=agent_id, access_token=instagram_access_token, channel=service)
                        await bot_handler.add_message(
                            sender_id, text_body, audio_transcription, image_url, share_url, story_url, reply_id)
                    except Exception as add_msg_err:
                        logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})
    except Exception as e:
        logging.error(f"[process_insta_event] unexpected error: {e}")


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
        # Проверяем подпись
        raw_body = await request.body()
        if not verify_signature(raw_body, x_hub_signature_256):
            logging.warning('Неверная подпись X-Hub-Signature-256')
            return JSONResponse(status_code=403, content={"status": "error", "message": "Invalid signature"})

        # Разбор JSON
        data = json.loads(raw_body)

        # Валидация структуры
        if data.get("object") != "instagram" or not data.get("entry"):
            return JSONResponse(content={"status": "error", "message": "Bad payload structure"}, status_code=400)

        # Уносим всю логику в фон
        asyncio.create_task(process_insta_event(data))
        return JSONResponse({"status":"success"}, status_code=200)
