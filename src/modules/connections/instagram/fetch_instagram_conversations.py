import json
import httpx
import logging
import asyncio

# Замените эти значения на реальные токен доступа и идентификаторы
ACCESS_TOKEN = "<INSTAGRAM_ACCESS_TOKEN>"
TARGET_USER_ID = "<IGSID>"            # Идентификатор Instagram для поиска разговора с конкретным пользователем
CONVERSATION_ID = "<CONVERSATION_ID>"   # Идентификатор разговора для получения сообщений

# Базовый URL для запросов к Instagram Graph API с указанием версии API
BASE_URL = "https://graph.instagram.com/v22.0"

# Функция для получения списка разговоров для профессиональной учетной записи Instagram
async def get_conversations(access_token: str):
    url = f"{BASE_URL}/me/conversations"
    params = {
        "platform": "instagram", 
        "access_token": access_token
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        logging.info(f"Список разговоров: {json.dumps(data, indent=4, ensure_ascii=False)}")
        return data
    else:
        logging.error(f"Ошибка получения списка разговоров: {response.text}")
        return None

# Функция для поиска разговора с конкретным пользователем по его Instagram ID
async def get_conversation_with_user(access_token: str, user_id: str):
    url = f"{BASE_URL}/me/conversations"
    params = {
        "user_id": user_id, 
        "access_token": access_token
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        logging.info(f"Разговор с пользователем: {json.dumps(data, indent=4, ensure_ascii=False)}")
        return data
    else:
        logging.error(f"Ошибка получения разговора с пользователем {user_id}: {response.text}")
        return None

# Функция для получения списка сообщений в разговоре
async def get_messages_in_conversation(access_token: str, conversation_id: str):
    url = f"{BASE_URL}/{conversation_id}"
    params = {
        "fields": "messages", 
        "access_token": access_token
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        logging.info(f"Список сообщений в разговоре: {json.dumps(data, indent=4, ensure_ascii=False)}")
        return data
    else:
        logging.error(f"Ошибка получения сообщений в разговоре {conversation_id}: {response.text}")
        return None

# Функция для получения подробной информации о сообщении
async def get_message_details(access_token: str, message_id: str):
    url = f"{BASE_URL}/{message_id}"
    params = {
        "fields": "id,created_time,from,to,message", 
        "access_token": access_token
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
    if response.status_code == 200:
        message_data = response.json()
        logging.info(f"Детали сообщения: {json.dumps(message_data, indent=4, ensure_ascii=False)}")
        return message_data
    else:
        logging.error(f"Ошибка получения деталей сообщения {message_id}: {response.text}")
        return None


# Функция для получения сообщения по user_id и message_id
async def get_user_message_by_id(access_token: str, user_id: str, message_id: str):
    message_data = await get_message_details(access_token, message_id)
    if not message_data:
        logging.error("Не удалось получить данные по сообщению.")
        return None

    # Проверяем, что сообщение отправлено указанным пользователем
    sender_id = message_data.get("from", {}).get("id")
    if sender_id == user_id:
        return message_data.get("message")

    # Если сообщение не отправлено пользователем, проверяем список получателей
    recipients = message_data.get("to", {}).get("data", [])
    recipient_ids = [recipient.get("id") for recipient in recipients]
    if user_id in recipient_ids:
        return message_data.get("message")

    logging.error("Сообщение не принадлежит пользователю с указанным id")
    return None

