import os
import httpx
import asyncio
import logging
from typing import List, Optional
from cryptography.fernet import Fernet

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Базовый URL для запросов к Instagram Graph API
BASE_URL = "https://graph.instagram.com/v22.0"

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    raise ValueError("ENCRYPTION_KEY не задан в переменных окружения")
cipher = Fernet(ENCRYPTION_KEY)

async def send_message_user(
    access_token, 
    user_id, 
    assistant_text: str = None,
    assistant_images: Optional[List[str]] = None,
    assistant_audio = None, 
    assistant_video = None, 
    assistant_post = None
):
    # URL для отправки сообщений
    url = f"{BASE_URL}/me/messages"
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

    for img_url in (assistant_images or []):
        messages.append({
            "recipient": {"id": user_id},
            "message": {
                "attachment": {
                    "type": "image",
                    "payload": {"url": img_url}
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
        
    # Отправляем каждое сообщение отдельно
    async with httpx.AsyncClient() as client:
        for msg in messages:
            try:
                response = await client.post(url, headers=headers, json=msg)
                logger.info(f"Отправка сообщения: {msg}")
                logger.info(f"Статус код: {response.status_code}")
            except Exception as e:
                logger.error(f"Ошибка отправки {msg}: {e}")
            await asyncio.sleep(1)