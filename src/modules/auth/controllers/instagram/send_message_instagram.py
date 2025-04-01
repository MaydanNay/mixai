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
    # Здесь instagram_user_id может быть передан или определён как константа
    instagram_user_id = 3126878086230

    access_token = await get_access_token(instagram_user_id)
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    messages = {
        "recipient": {
            "id": user_id
        },
        "message": {
            "text": assistant_text
        }
    }
    
    if assistant_image:
        messages = {
            "recipient": {
                "id": user_id
            },
            "message": {
                "attachment": {
                    "type": "image",
                    "payload": {
                        "url": assistant_image,
                    }
                }
            }
        }

    if assistant_audio or assistant_video:
        messages = {
            "recipient": {
                "id": user_id
            },
            "message": {
                "attachment": {
                    "type": "audio",  # Или "video", если требуется
                    "payload": {
                        "url": assistant_audio or assistant_video,
                    }
                }
            }
        }

    if assistant_post:
        messages = {
            "recipient": {
                "id": user_id
            },
            "message": {
                "attachment": {
                    "type": "MEDIA_SHARE",
                    "payload": {
                        "id": assistant_post,
                    }
                }
            }
        }

    async with httpx.AsyncClient() as client:
        response = await client.post(url, headers=headers, json=messages)

    logger.info(f"Статус код: {response.status_code}")
    logger.info(f"Ответ сервера: {response.text}")
