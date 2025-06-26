import os
import httpx
import asyncio
import logging
from cryptography.fernet import Fernet

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Базовый URL для запросов к Instagram Graph API
BASE_URL = "https://graph.instagram.com/v22.0"

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

async def send_message_user(
    access_token, 
    user_id, 
    assistant_text, 
    assistant_image=None, 
    assistant_audio=None, 
    assistant_video=None, 
    assistant_post=None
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
        
    # Отправляем каждое сообщение отдельно
    async with httpx.AsyncClient() as client:
        for msg in messages:
            response = await client.post(url, headers=headers, json=msg)
            logger.info(f"Отправка сообщения: {msg}")
            logger.info(f"Статус код: {response.status_code}")
            logger.info(f"Ответ сервера: {response.text}")
            await asyncio.sleep(1)







# async def send_message_user(
#     access_token, 
#     user_id, 
#     assistant_text, 
#     attachments=[]  # Новый параметр — список вложений
# ):
#     url = f"{BASE_URL}/me/messages"

#     headers = {
#         "Authorization": f"Bearer {access_token}",
#         "Content-Type": "application/json"
#     }

#     messages = []

#     # Добавляем текстовое сообщение, если есть
#     if assistant_text:
#         messages.append({
#             "recipient": {"id": user_id},
#             "message": {"text": assistant_text}
#         })

#     # Обрабатываем каждое вложение
#     for att in attachments:
#         if att['type'] == 'image':
#             messages.append({
#                 "recipient": {"id": user_id},
#                 "message": {
#                     "attachment": {
#                         "type": "image",
#                         "payload": {"url": att['url']}
#                     }
#                 }
#             })
#         elif att['type'] == 'audio':
#             messages.append({
#                 "recipient": {"id": user_id},
#                 "message": {
#                     "attachment": {
#                         "type": "audio",
#                         "payload": {"url": att['url']}
#                     }
#                 }
#             })
#         # Можно добавить другие типы: video и т.д.

#     # Отправляем все сообщения
#     async with httpx.AsyncClient() as client:
#         for msg in messages:
#             response = await client.post(url, headers=headers, json=msg)
#             logger.info(f"Отправка сообщения: {msg}")
#             logger.info(f"Статус код: {response.status_code}")
#             logger.info(f"Ответ сервера: {response.text}")
#             await asyncio.sleep(1)  # Пауза между сообщениями