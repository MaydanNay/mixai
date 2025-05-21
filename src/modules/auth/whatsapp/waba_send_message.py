import os
import httpx
import asyncio
import aiohttp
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
    access_token: str,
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
    """Отправляет сообщение через WhatsApp Cloud API."""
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
        message["image"] = {"link": image_url}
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
        await asyncio.sleep(1)  # Задержка перед повторной попыткой
    logger.error(f"Не удалось отправить сообщение после {max_retries} попыток: {recipient}")



# async def send_whatsapp_message(
#     access_token: str,
#     phone_number_id: str,
#     recipient: str,
#     text: str = None,
#     image_url: str = None,
#     audio_url: str = None,
#     video_url: str = None,
#     template_name: str = None,
#     template_language: str = "ru",
#     template_components: list = None
# ):
#     """Отправляет сообщения разных типов через WhatsApp Cloud API."""
#     messages = []
#     url = f"{BASE_URL}/{phone_number_id}/messages"
#     headers = {
#         "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}",
#         "Content-Type": "application/json"
#     }

#     # Текстовое сообщение
#     if text:
#         messages.append({
#             "messaging_product": "whatsapp",
#             "recipient_type": "individual",
#             "to": recipient,
#             "type": "text",
#             "text": {"preview_url": False, "body": text}
#         })

#     # Изображение
#     if image_url:
#         messages.append({
#             "messaging_product": "whatsapp",
#             "recipient_type": "individual",
#             "to": recipient,
#             "type": "image",
#             "image": {"link": image_url}
#         })

#     # Аудио или видео
#     if audio_url or video_url:
#         media_type = "audio" if audio_url else "video"
#         link = audio_url or video_url
#         messages.append({
#             "messaging_product": "whatsapp",
#             "recipient_type": "individual",
#             "to": recipient,
#             "type": media_type,
#             "media": {"link": link}
#         })

#     # Шаблонное сообщение
#     if template_name:
#         tpl = {
#             "name": template_name,
#             "language": {"code": template_language},
#             "components": template_components or []
#         }
#         messages.append({
#             "messaging_product": "whatsapp",
#             "recipient_type": "individual",
#             "to": recipient,
#             "type": "template",
#             "template": tpl
#         })

#     # Отправляем каждое сообщение последовательно с задержкой
#     async with httpx.AsyncClient() as client:
#         for msg in messages:
#             response = await client.post(url, headers=headers, json=msg)
#             logger.info(f"Отправка: {msg}")
#             logger.info(f"Код ответа: {response.status_code}")
#             logger.info(f"Тело ответа: {response.text}")
#             await asyncio.sleep(1)