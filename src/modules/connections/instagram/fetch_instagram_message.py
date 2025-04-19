import json
import logging

from src.server.http_client import fetch_with_retry
from src.modules.bot.utils.process_user_image import url_image

# Базовый URL для запросов к Instagram Graph API
BASE_URL = "https://graph.instagram.com/v22.0"

# Функция для получения подробной информации о сообщении
async def get_message_details(access_token: str, message_id: str):
    url = f"{BASE_URL}/{message_id}"
    params = {
        "fields": "id,created_time,from,to,message,reactions,attachments,story,shares", 
        "access_token": access_token
    }
    try:
        message_data = await fetch_with_retry(url, params)
        logging.info(f"Детали сообщения: {json.dumps(message_data, indent=4, ensure_ascii=False)}")
        return message_data
    except Exception as e:
        logging.error(f"Ошибка получения деталей сообщения {message_id}: {e}")
        return None


# Функция для получения сообщения по user_id и message_id
async def get_user_message_by_id(access_token: str, user_id: str, message_id: str):
    message_data = await get_message_details(access_token, message_id)
    if not message_data:
        logging.error("Не удалось получить данные по сообщению.")
        return None

    # Извлекаем текст
    text = message_data.get("message")

    # Извлекаем URL первого вложения (если есть)
    image_url = None
    attachments = message_data.get("attachments", {}).get("data", [])
    if attachments:
        image_data = attachments[0].get("image_data", {}).get("url")
        image_url = await url_image(user_id, image_data)

    # Проверяем отправителя
    sender_id = message_data.get("from", {}).get("id")
    if sender_id != user_id:
        logging.warning(f"Сообщение {message_id} не от пользователя {user_id}. Отправитель: {sender_id}")
        return None

    return {
        "text": text, "image_url": image_url
    }