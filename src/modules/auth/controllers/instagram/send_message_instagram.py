import asyncio
import logging
import os
import httpx
import ast
from cryptography.fernet import Fernet

from src.database.db_connection import db_conn

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

# URL для отправки сообщений
url = "https://graph.instagram.com/v21.0/me/messages"

async def get_access_token(instagram_user_id):
    query = "SELECT instagram_user_id, access_token, expires_in FROM meta.instagram_tokens WHERE instagram_user_id = $1;"
    tokens = await db_conn.execute_query(query, (str(instagram_user_id),))
    
    if not tokens:
        raise ValueError(f"Токен не найден для instagram_user_id: {instagram_user_id}")
    
    # Извлекаем первую запись
    row = tokens[0]
    _instagram_user_id, encrypted_token, expires_in = row
    logger.info(f"Зашифрованный токен: {encrypted_token}")
    
    # Если токен получен в виде строки, преобразуем его в bytes
    if isinstance(encrypted_token, str):
        try:
            # Преобразование строкового представления байтов в настоящий объект bytes
            encrypted_token = ast.literal_eval(encrypted_token)
        except Exception as e:
            logger.error(f"Не удалось преобразовать токен из строки в байты: {e}")
            raise
    
    access_token = cipher.decrypt(encrypted_token).decode()
    logger.info(f"Дешифрованный токен: {access_token}")
    
    return access_token

async def send_message_user(user_id, assistant_text, assistant_image, assistant_audio=None, assistant_video=None, assistant_post=None):
    instagram_user_id = 9653126878086230

    access_token = await get_access_token(instagram_user_id)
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
