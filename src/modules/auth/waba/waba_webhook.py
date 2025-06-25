from datetime import datetime, timezone
import os
import json
import hmac
import uuid
import httpx
import hashlib
import logging
import asyncio
import aiofiles
from typing import Any
from cryptography.fernet import InvalidToken, Fernet
from fastapi.responses import PlainTextResponse, JSONResponse
from fastapi import APIRouter, Query, Request, BackgroundTasks, Header, HTTPException

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.modules.bots.handler.handler_whatsapp import handler_whatsapp
from src.modules.bots.utils.process_user_audio import transcribe_audio_url
from src.modules.clients.chat.controllers.conn_manager import manager_chat
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# Глобальные переменные
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
META_APP_SECRET = os.getenv("META_APP_SECRET")
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
GRAPH_API_URL = "https://graph.facebook.com/v22.0"

# Настройка шифрования
key = os.getenv("ENCRYPTION_KEY")
if not key:
    raise ValueError("ENCRYPTION_KEY не задан")
cipher = Fernet(key)

# Хранилище обработчиков
_bot_handlers = {}

import os
import uuid
import aiofiles
import httpx
import logging

async def download_and_save_media(media_url: str, mime_type: str, access_token: str) -> str:
    """
    Скачивает медиафайл по URL и сохраняет его локально, возвращая локальный URL.
    
    Args:
        media_url (str): URL медиафайла от WhatsApp API.
        mime_type (str): MIME-тип файла (например, "audio/ogg").
        access_token (str): Токен доступа для аутентификации запроса.
    
    Returns:
        str: Локальный URL сохраненного файла или пустая строка в случае ошибки.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(media_url, headers={"Authorization": f"Bearer {access_token}"})
        if response.status_code == 200:
            content = response.content
            ext = get_extension_from_mime(mime_type)
            unique_id = uuid.uuid4().hex
            new_filename = f"{unique_id}{ext}"
            file_path = os.path.join("uploads", new_filename)
            os.makedirs("uploads", exist_ok=True)
            async with aiofiles.open(file_path, "wb") as f:
                await f.write(content)
            return f"/uploads_files/{new_filename}"
        else:
            logging.error(f"Не удалось скачать медиа: {response.status_code}")
            return ""

def get_extension_from_mime(mime_type: str) -> str:
    """
    Определяет расширение файла на основе MIME-типа.
    
    Args:
        mime_type (str): MIME-тип файла.
    
    Returns:
        str: Расширение файла (например, ".ogg").
    """
    mime_to_ext = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "audio/ogg": ".ogg",
        "audio/mpeg": ".mp3",
        "audio/wav": ".wav",
        "video/mp4": ".mp4",
    }
    return mime_to_ext.get(mime_type, ".bin")

async def download_and_save_image(img_url: str, access_token: str) -> str:
    async with httpx.AsyncClient() as client:
        response = await client.get(img_url, headers={"Authorization": f"Bearer {access_token}"})
        if response.status_code == 200:
            content = response.content
            ext = ".jpg"
            unique_id = uuid.uuid4().hex
            new_filename = f"{unique_id}{ext}"
            file_path = os.path.join("uploads", new_filename)
            os.makedirs("uploads", exist_ok=True)
            async with aiofiles.open(file_path, "wb") as f:
                await f.write(content)
            return f"/uploads_files/{new_filename}"
        else:
            logging.error(f"Не удалось скачать изображение: {response.status_code}")
            return ""

async def fetch_business_avatar(phone_number_id: str, access_token: str) -> str:
    """Возвращает profile_picture_url бизнес‑аккаунта"""
    url = f"{GRAPH_API_URL}/{phone_number_id}/whatsapp_business_profile"
    params = {
        "fields": "profile_picture_url",
        "access_token": access_token
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        data = r.json()
        return data.get("profile_picture_url", "")


def verify_signature(raw_body: bytes, sig_header: str) -> bool:
    """Проверяет HMAC-SHA256 подпись"""
    if not sig_header:
        return False
    received = sig_header.split("=", 1)[-1]
    expected = hmac.new(META_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(received, expected)


async def get_bot_handler(agent_id: str, access_token: str, channel: str, phone_number_id: str):
    if agent_id not in _bot_handlers:
        handler = UserMessageHandler(
            agent_id,
            process_callback=process_callback,
            access_token=access_token,
            channel=channel,
            phone_number_id=phone_number_id
        )
        await handler.start()
        _bot_handlers[agent_id] = handler
    return _bot_handlers[agent_id]

async def cleanup_bot_handlers():
    global _bot_handlers
    for agent_id in list(_bot_handlers.keys()):
        if not _bot_handlers[agent_id].is_active():
            del _bot_handlers[agent_id]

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
        logging.exception(f"[get_bot_customer_messages] {e}")
        return []


async def save_db(
    business_id: str, agent_id: str, business_name: str, service: str,
    access_token: str, phone_id: str, customer_id: str, customer_name: str,
    customer_message: dict, customer_avatar: str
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
        created_at = datetime.now(timezone.utc).isoformat()
        if msgs:
            created_at = msgs[-1]["created_at"].isoformat()
            
        # Формируем данные для отправки websocket
        message_data = {
            "type": "new_message",
            "business_id": business_id,
            "customer_id": customer_id,
            "message": {
                "role": "customer",
                "text_response": customer_message["content"],
                "attachments": customer_message["attachments"],
                "created_at": created_at
            }
        }
        await manager_chat.send_personal_message(message_data, agent_id)
    except Exception as bg_task_err:
        logging.error(f"[save_db] {bg_task_err}")

async def process_whatsapp_event(data: dict[str, Any]):
    try:
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                if change.get("field") != "messages":
                    continue

                wa_account_id = entry.get("id")
                value = change.get("value", {})
                meta = value.get("metadata", {})
                phone_id = meta.get("phone_number_id")
                display_ph = meta.get("display_phone_number")

                contacts = value.get("contacts", [])
                msgs = value.get("messages", [])
                if not contacts or not msgs:
                    continue

                # Пропускаем эхо‑сообщения
                msg = msgs[0]
                if msg.get("is_echo"):
                    continue

                contact = contacts[0]
                customer_id = contact.get("wa_id")
                customer_name = contact.get("profile", {}).get("name", "")
                from_number = msg.get("from")

                # Получаем токен из БД
                rows = await db_conn.execute_query('''
                    SELECT business_id, agent_id, waba_access_token
                    FROM services.whatsapp_business
                    WHERE waba_phone_number_id = $1
                ''', params=(phone_id,))
                if not rows:
                    logging.error(f"[process] no record for phone_id={phone_id}")
                    continue

                rec = rows[0]
                business_id = rec["business_id"]
                agent_id = rec["agent_id"]
                enc_token = rec["waba_access_token"]

                # Декодируем токен
                try:
                    token_bytes = enc_token.encode()
                    waba_token = cipher.decrypt(token_bytes).decode()
                except InvalidToken:
                    logging.error(f"Invalid token for phone_id={phone_id}")
                    continue
                
                # Обработка вложений
                if msg["type"] == "image":
                    media_id = msg["image"]["id"]
                    text_body = msg["image"].get("caption", "")
                    async with httpx.AsyncClient() as client:
                        response = await client.get(
                            f"{GRAPH_API_URL}/{media_id}",
                            headers={"Authorization": f"Bearer {waba_token}"}
                        )
                        media_data = response.json()
                        img_url = media_data.get("url")
                    saved_url = await download_and_save_image(img_url, waba_token)
                    attachments = [saved_url] if saved_url else []
                # elif msg["type"] == "audio":
                #     media_id = msg["audio"]["id"]
                #     async with httpx.AsyncClient() as client:
                #         response = await client.get(
                #             f"{GRAPH_API_URL}/{media_id}",
                #             headers={"Authorization": f"Bearer {waba_token}"}
                #         )
                #         media_data = response.json()
                #         audio_url = media_data.get("url")
                #     # saved_audio = await download_and_save_audio(audio_url, waba_token)
                #     # text_body = await transcribe_audio_url(saved_audio)  # Предполагается, что функция реализована
                #     attachments = [audio_url] if audio_url else []
                #     logging.info(f"attachments {attachments}")
                elif msg["type"] == "audio":
                    media_id = msg["audio"]["id"]
                    async with httpx.AsyncClient() as client:
                        response = await client.get(
                            f"{GRAPH_API_URL}/{media_id}",
                            headers={"Authorization": f"Bearer {waba_token}"}
                        )
                        media_data = response.json()
                        audio_url = media_data.get("url")
                        mime_type = media_data.get("mime_type", "audio/ogg")
                    saved_url = await download_and_save_media(audio_url, mime_type, waba_token)
                    attachments = [saved_url] if saved_url else []
                    text_body = "Аудиосообщение"  # Можно оставить или убрать в зависимости от требований
                else:
                    text_body = msg.get("text", {}).get("body", "")
                    attachments = []
                    
                # Вызываем хендлер и отправляем ответ
                try:
                    audio, img_url, share_url, story_url, reply_id = await handler_whatsapp(
                        from_number, attachments, msg.get("reply_to", {}), msg["type"], waba_token)
                except Exception as e:
                    logging.error(f"[process] handler_whatsapp error: {e}")
                    continue
                if msg["type"] == "audio":
                    text_body = audio

                # Получаем URL аватарки бизнес‑аккаунта
                try:
                    business_avatar_url = await fetch_business_avatar(phone_id, waba_token)
                    logging.info(f"business_avatar_url {business_avatar_url}")
                except Exception as e:
                    logging.error(f"[fetch_business_avatar] {e}")
                    business_avatar_url = ""
                
                # Определяем канал связи 
                service = data.get("object")

                customer_message = {
                    "role": "customer",
                    "content": text_body,
                    "attachments": attachments
                }
                
                # Сохраняем данные в БД
                asyncio.create_task(save_db(
                    business_id, agent_id, display_ph,
                    service, enc_token, phone_id, from_number, 
                    customer_name, customer_message, business_avatar_url
                ))

                try:
                    bot_h = await get_bot_handler(agent_id=agent_id, access_token=waba_token, channel=service, phone_number_id=phone_id)
                    await bot_h.add_message(
                        from_number, text_body, audio, img_url, share_url, story_url, reply_id
                    )
                except Exception as e:
                    logging.error(f"[process] add_message error: {e}")
    except Exception as e:
        logging.error(f"[process_whatsapp_event] unexpected error: {e}")

def webhook_whatsapp(private_router: APIRouter):
    @private_router.get("/whatsapp/business/webhook")
    async def verify_webhook(
        hub_mode: str  = Query(..., alias="hub.mode"),
        hub_challenge: str = Query(..., alias="hub.challenge"),
        hub_token: str = Query(..., alias="hub.verify_token")
    ):
        logging.info(f"[verify] mode={hub_mode}, token={hub_token}")
        if hub_mode == "subscribe" and hub_token == VERIFY_TOKEN:
            return PlainTextResponse(hub_challenge, status_code=200)
        raise HTTPException(status_code=403, detail="Verification token mismatch")

    @private_router.post("/whatsapp/business/webhook")
    async def handle_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_hub_signature_256: str = Header(None, alias="X-Hub-Signature-256")
    ):
        # Проверка подписи
        raw_body = await request.body()
        if not verify_signature(raw_body, x_hub_signature_256):
            logging.warning("[handle_webhook] Invalid signature")
            raise HTTPException(status_code=403, detail="Invalid signature")

        # Разбор JSON
        data = json.loads(raw_body)
        logging.info(f"Данные из WABA: {json.dumps(data, indent=4, ensure_ascii=False)}\n\n")

        # Валидация структуры
        if data.get("object") != "whatsapp_business_account" or not data.get("entry"):
            return JSONResponse(content={"status": "error", "message": "Bad payload structure"}, status_code=400)

        # Уносим всю логику в фон
        asyncio.create_task(process_whatsapp_event(data))

        return JSONResponse({"status":"success"}, status_code=200)