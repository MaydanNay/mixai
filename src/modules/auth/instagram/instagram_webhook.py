import os
import json
import asyncio
import logging
from typing import Any
from cryptography.fernet import Fernet
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query, Header

from src.database.db_connection import db_conn
from src.database.db_queries_history import db_history
from src.modules.bots.handler import handler_bot
from src.modules.auth.utils.verify_signature import verify_signature
from src.modules.bots.handler.handler_services import handler_services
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

async def process_insta_event(data: dict[str, Any]):
    service = data.get("object")
    for entry in data['entry']:
        errors = []
        for msg_event in entry.get('messaging', []):
            try:
                message = msg_event.get('message')
                if message:
                    if message.get('is_echo'):
                        continue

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
                    attachments_out: list[dict] = []

                    # Извлекаем данные из БД
                    rows = await db_conn.execute_query("""
                        SELECT business_id, agent_id, instagram_access_token 
                        FROM services.instagram_business 
                        WHERE auth_instagram_id = $1
                    """, params=(user_agent_id,))
                    if not rows:
                        logging.error(f"No record for auth_instagram_id={user_agent_id}")
                        return JSONResponse(status_code=404, content={"status": "error", "message": "No token found"})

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
                        result = await handler_services(sender_id, attachments, message.get('reply_to', {}))
                        audio_urls = result["audio_url"]
                        audio_transcripts = result["audio_transcription"]
                        image_url = result["image_url"]
                        share_url = result["share_url"]
                        story_url = result["story_url"]
                        reply_id = result["reply_id"]
                    except Exception as e:
                        logging.error(f"Handler error: {e}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Handler error"})
                    
                    customer_message = {
                        "role": "customer",
                        "content": text_body or "",
                        "attachments": attachments_out
                    }

                    if audio_urls and audio_transcripts:
                        customer_message["content"] = audio_transcripts
                        for url in audio_urls:
                            attachments_out.append({"type": "audio", "payload": {"url": url}})
                    if image_url:
                        for url in image_url:
                            attachments_out.append({"type": "image", "payload": { "url": url }})
                    if share_url:
                        for url in share_url:
                            attachments_out.append({"type": "image", "payload": { "url": url }})
                    if story_url:
                        for url in story_url:
                            attachments_out.append({"type": "image", "payload": { "url": url }})

                    # Сохраняем данные в БД
                    asyncio.create_task(db_history(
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

                    # Проверка режима "ручного ответа"
                    bot_handler = await handler_bot.get_bot_handler(
                        agent_id = agent_id, 
                        access_token = instagram_access_token, 
                        channel = service,
                        manager = None,
                        customer_name = None,
                        phone_number_id = None,
                        agent_name = None
                    )
                    if not await bot_handler.is_manual_response(sender_id):
                        await bot_handler.add_message(sender_id, text_body, audio_transcripts, image_url, share_url, story_url, reply_id)
            except Exception as e:
                    errors.append(f"Error processing message: {e}")
        if errors:
            logging.error(f"Errors occurred: {errors}")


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
        if not verify_signature(raw_body, x_hub_signature_256, INSTAGRAM_APP_SECRET):
            logging.warning('Неверная подпись X-Hub-Signature-256')
            return JSONResponse(status_code=403, content={"status": "error", "message": "Invalid signature"})

        # Разбор JSON
        data = json.loads(raw_body)
        if data.get("object") != "instagram" or not data.get("entry"):
            return JSONResponse(content={"status": "error", "message": "Bad payload structure"}, status_code=400)

        # logging.info(f"Данные из Instagram: {json.dumps(data, indent=4, ensure_ascii=False)}\n\n")
        asyncio.create_task(process_insta_event(data))

        return JSONResponse({"status":"success"}, status_code=200)