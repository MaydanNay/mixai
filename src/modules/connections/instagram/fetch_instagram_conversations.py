import json
import logging

from src.server.http_client import fetch_with_retry

# Базовый URL для запросов к Instagram Graph API
BASE_URL = "https://graph.instagram.com/v22.0"

# Функция для получения списка разговоров для профессиональной учетной записи Instagram
async def get_conversations(access_token: str):
    url = f"{BASE_URL}/me/conversations"
    params = {
        "platform": "instagram", 
        "access_token": access_token
    }
    try:
        data = await fetch_with_retry(url, params)
        logging.info(f"Список разговоров: {json.dumps(data, indent=4, ensure_ascii=False)}")
        return data
    except Exception as e:
        logging.error(f"Не удалось получить список разговоров: {e}")
        return None

# Функция для поиска разговора с конкретным пользователем по его Instagram ID
async def get_conversation_with_user(access_token: str, user_id: str):
    url = f"{BASE_URL}/me/conversations"
    params = {
        "user_id": user_id, 
        "access_token": access_token
    }
    try:
        data = await fetch_with_retry(url, params)
        logging.info(f"Список разговоров: {json.dumps(data, indent=4, ensure_ascii=False)}")
        return data
    except Exception as e:
        logging.error(f"Не удалось получить список разговоров с  {user_id}: {e}")
        return None

# Функция для получения списка сообщений в разговоре
async def get_messages_in_conversation(access_token: str, conversation_id: str):
    url = f"{BASE_URL}/{conversation_id}"
    params = {
        "fields": "messages", 
        "access_token": access_token
    }
    try:
        data = await fetch_with_retry(url, params)
        logging.info(f"Список сообщений в разговоре: {json.dumps(data, indent=4, ensure_ascii=False)}")
        return data
    except Exception as e:
        logging.error(f"Не удалось получить список в разговоре {conversation_id}: {e}")
        return None

