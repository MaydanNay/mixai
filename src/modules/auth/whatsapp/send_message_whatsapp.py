import os
import httpx
import asyncio
import logging
from cryptography.fernet import Fernet
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv('src/config/.env', override=True)

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Базовый URL для WhatsApp Cloud API (Graph API)
BASE_URL = "https://graph.facebook.com/v22.0"
ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
PHONE_ID = os.getenv("WHATSAPP_PHONE_ID")

# Настройка шифрования (при желании можно шифровать внутренние данные)
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY) if ENCRYPTION_KEY else None

def a(access_token):
    url = f"{BASE_URL}/1178674743578545?fields=health_status"
    headers = {
        "Authorization": f"Bearer {access_token}",
    }
    with httpx.Client() as client:
        response = client.post(url, headers=headers)
        logging.info(response)

async def send_whatsapp_message(
    access_token: str,
    phone_number_id: str,
    recipient: str,
    text: str = None,
    image_url: str = None,
    audio_url: str = None,
    video_url: str = None,
    template_name: str = None,
    template_language: str = "en_US",
    template_components: list = None
):
    """Отправляет сообщения разных типов через WhatsApp Cloud API.
    """
    url = f"{BASE_URL}/{phone_number_id}/messages"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    messages = []

    # Текстовое сообщение
    if text:
        messages.append({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "text",
            "text": {"preview_url": False, "body": text}
        })

    # Изображение
    if image_url:
        messages.append({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "image",
            "image": {"link": image_url}
        })

    # Аудио или видео
    if audio_url or video_url:
        media_type = "audio" if audio_url else "video"
        link = audio_url or video_url
        messages.append({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": media_type,
            "media": {"link": link}
        })

    # Шаблонное сообщение
    if template_name:
        tpl = {
            "name": template_name,
            "language": {"code": template_language},
            "components": template_components or []
        }
        messages.append({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "template",
            "template": tpl
        })

    # Отправляем каждое сообщение последовательно с задержкой
    async with httpx.AsyncClient() as client:
        for msg in messages:
            response = await client.post(url, headers=headers, json=msg)
            logger.info(f"Отправка: {msg}")
            logger.info(f"Код ответа: {response.status_code}")
            logger.info(f"Тело ответа: {response.text}")
            await asyncio.sleep(1)

a(ACCESS_TOKEN)