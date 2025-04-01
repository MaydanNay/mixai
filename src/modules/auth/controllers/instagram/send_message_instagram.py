import logging
import requests
import os
import logging
from cryptography.fernet import Fernet

from src.database.db_connection import db_conn

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

# URL и токен авторизации
url = "https://graph.instagram.com/v21.0/me/messages"
# token = "IGAAKi8AS9NYFBZAE84UV9lQnJIQ0d3LXZAsV2F2VlhUU2NQRl9QcnktS3hoZAk1rRk9GbTZALUVd0SnB0X3M5dXpKaVdPWHJCSjNLdlRDenE4YjJZAYlNVSmdIVXNkY1FlSGE0cXNfUjZAPYmtXV3cwQ09Sd2JR"

async def get_access_token(instagram_user_id):
    query = "SELECT instagram_user_id, access_token, expires_in FROM meta.instagram_tokens WHERE instagram_user_id = $1;"
    tokens = await db_conn.execute_query(query, (str(instagram_user_id),))

    instagram_user_id, encrypted_token, expires_in = tokens
    logger.info(encrypted_token)

    access_token = cipher.decrypt(encrypted_token).decode()
    logger.info(access_token)

    return access_token

# Текст сообщения
assistant_text = ""
assistant_image = ""

# ID получателя
user_id = ""

async def send_message_user(user_id, assistant_text, assistant_image, assistant_audio=None, assistant_video=None, assistant_post=None):
    logger.info(f"в send_messages: {instagram_user_id}")
    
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
            "message" : {
                "attachment":{
                    "type": "audio",  # Or set to video 
                    "payload": {
                        "url": assistant_audio or assistant_video,
                    }
                }
            }
        }

    if assistant_post:
        messages ={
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

    # Отправка POST-запроса
    response = requests.post(url, headers=headers, json=messages)

    # Вывод результата запроса
    logging.info(f"Статус код: {response.status_code}")
    logging.info(f"Ответ сервера: {response.text}")