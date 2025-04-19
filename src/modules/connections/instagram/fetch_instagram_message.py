import json
import logging

from src.server.http_client import fetch_with_retry

# Базовый URL для запросов к Instagram Graph API
BASE_URL = "https://graph.instagram.com/v22.0"

# Функция для получения подробной информации о сообщении
async def get_message_details(access_token: str, message_id: str):
    url = f"{BASE_URL}/{message_id}"
    params = {
        "fields": "id,created_time,from,to,message", 
        "access_token": access_token
    }
    try:
        message_data = await fetch_with_retry(url, params)
        logging.info(f"Детали сообщения: {json.dumps(message_data, indent=4, ensure_ascii=False)}")
        return message_data
    except Exception as e:
        logging.error(f"Ошибка получения деталей сообщения {message_id}: {e}")
        return None

async def get_message_attachments(access_token: str, message_id: str):
    url = f"{BASE_URL}/{message_id}/attachments"
    params = {"access_token": access_token}
    result = await fetch_with_retry(url, params)
    image = result.get("data", [])
    logging.info(f"Детали сообщения с изображения: {json.dumps(image, indent=4, ensure_ascii=False)}")

    return result.get("data", [])

# Функция для получения сообщения по user_id и message_id
async def get_user_message_by_id(access_token: str, user_id: str, message_id: str):
    message_data = await get_message_details(access_token, message_id)
    if not message_data:
        logging.error("Не удалось получить данные по сообщению.")
        return None

    message_image = get_message_attachments(access_token, message_id)
    if not message_image:
        logging.error("Не удалось получить данные по сообщению.")
        return None
    
    logging.error("Сообщение не принадлежит пользователю с указанным id")

    # Проверяем, что сообщение отправлено указанным пользователем
    sender_id = message_data.get("from", {}).get("id")
    if sender_id == user_id:
        return message_data.get("message")

    # Если сообщение не отправлено пользователем, проверяем список получателей
    recipients = message_data.get("to", {}).get("data", [])
    recipient_ids = [recipient.get("id") for recipient in recipients]
    if user_id in recipient_ids:
        return message_data.get("message")

    return None