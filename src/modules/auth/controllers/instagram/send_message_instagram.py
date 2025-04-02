import os
import httpx
import asyncio
import logging
from cryptography.fernet import Fernet

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

async def send_message_user(
        access_token = None, user_id = None, 
        assistant_text=None, assistant_image=None, 
        assistant_audio=None, assistant_video=None, assistant_post=None
    ):

    # URL для отправки сообщений
    url = "https://graph.instagram.com/v21.0/me/messages"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    # Формируем список сообщений для отправки
    messages = []

    if assistant_text:
        messages.append({
            "recipient": {"id": user_id},
            "message": {"text": assistant_text}
        })

    if assistant_image:
        messages.append({
            "recipient": {"id": user_id},
            "message": {
                "attachment": {
                    "type": "image",
                    "payload": {"url": assistant_image}
                }
            }
        })

    if assistant_audio or assistant_video:
        messages.append({
            "recipient": {"id": user_id},
            "message": {
                "attachment": {
                    "type": "audio",  # или "video"
                    "payload": {"url": assistant_audio or assistant_video}
                }
            }
        })

    if assistant_post:
        messages.append({
            "recipient": {"id": user_id},
            "message": {
                "attachment": {
                    "type": "MEDIA_SHARE",
                    "payload": {"id": assistant_post}
                }
            }
        })

    async with httpx.AsyncClient() as client:
        # Отправляем каждое сообщение отдельно
        for msg in messages:
            await asyncio.sleep(0.5)
            response = await client.post(url, headers=headers, json=msg)
            logger.info(f"Отправка сообщения: {msg}")
            logger.info(f"Статус код: {response.status_code}")
            logger.info(f"Ответ сервера: {response.text}")
