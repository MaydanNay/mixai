import os
import httpx
import asyncio
import logging
from dotenv import load_dotenv
from cryptography.fernet import Fernet

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_URL = "https://graph.facebook.com/v22.0"
PHONE_ID = os.getenv("WHATSAPP_PHONE_ID")
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")

# Настройка шифрования (при желании можно шифровать внутренние данные)
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY) if ENCRYPTION_KEY else None

async def send_whatsapp_message(
    phone_number_id: str,
    recipient: str,
    text: str = None,
    image_url: str = None,
    audio_url: str = None,
    video_url: str = None,
    template_name: str = None,
    template_language: str = "ru",
    template_components: list = None
):
    url = f"{BASE_URL}/{phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    message = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
    }
    
    if template_name:
        message["type"] = "template"
        message["template"] = {
            "name": template_name,
            "language": {"code": template_language},
            "components": template_components or []
        }
    elif text:
        message["type"] = "text"
        message["text"] = {"preview_url": False, "body": text}
    elif image_url:
        message["type"] = "image"
        message["image"] = {"link": "https://scontent.whatsapp.net/v/t61.29466-34/491877742_1262847459181013_1070242191887790621_n.jpg?ccb=1-7&_nc_sid=8b1bef&_nc_ohc=IPszO57xAJMQ7kNvwHCRBWi&_nc_oc=AdmnhU9bDwRYV94oRNs1QLoXRUBCOt1jl-AA7bEW1BfhbO2v48lWzIKbv-QKhKju3kBp2e-vGJFc86miqOT4_6WI&_nc_zt=3&_nc_ht=scontent.whatsapp.net&edm=AH51TzQEAAAA&_nc_gid=kVbDWqMIhFSTnGNJ5wUMcQ&oh=01_Q5Aa1gFU3G5hXJoRSmuW8Wmax5afhF-UjeyNOntCdTlO_uPGZg&oe=685921C0"}
    elif audio_url:
        message["type"] = "audio"
        message["audio"] = {"link": audio_url}
    elif video_url:
        message["type"] = "video"
        message["video"] = {"link": video_url}
    else:
        logger.error(f"Не указан тип сообщения для получателя: {recipient}")
        return

    # Отправка с повторными попытками
    max_retries = 3
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, headers=headers, json=message)
                if response.status_code == 200:
                    logger.info(f"Сообщение отправлено: {recipient}")
                    return
                else:
                    logger.error(f"Ошибка отправки: {response.status_code} - {response.text}")
        except Exception as e:
            logger.error(f"Исключение при отправке: {e}")
        await asyncio.sleep(1)
    logger.error(f"Не удалось отправить сообщение после {max_retries} попыток: {recipient}")