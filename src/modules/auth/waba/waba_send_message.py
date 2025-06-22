import json
import os
import httpx
import asyncio
import logging

BASE_URL = "https://graph.facebook.com/v22.0"
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")

async def send_whatsapp_message(
    access_token: str,
    phone_number_id: str,
    recipient: str,
    text: str = None,
    image_url: str = None,
    audio_url: str = None,
    video_url: str = None,
    document_url: str = None,
    filename: str = None,
    caption: str = None,
    template_name: str = None,
    template_language: str = "ru",
    template_components: list = None
):
    url = f"{BASE_URL}/{phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {access_token}",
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
    elif text and not image_url:
        message["type"] = "text"
        message["text"] = {"preview_url": False, "body": text}
    elif image_url:
        message["type"] = "image"
        message["image"] = {"link": image_url}
        if caption:
            message["image"]["caption"] = caption
    elif document_url:
        message["type"] = "document"
        message["document"] = {"link": document_url}
        if filename:
            message["document"]["filename"] = filename
    elif audio_url:
        message["type"] = "audio"
        message["audio"] = {"link": audio_url}
    elif video_url:
        message["type"] = "video"
        message["video"] = {"link": video_url}
        if caption:
            message["video"]["caption"] = caption
    else:
        logging.error(f"Не указан тип сообщения для получателя: {recipient}")
        return {"success": False, "error": "No message type specified"}

    # Отправка с повторными попытками
    max_retries = 3
    # for attempt in range(max_retries):
    for attempt in range(1, max_retries + 1):
        try:
            logging.info(f"Отправляем запрос WABA: {json.dumps(message, ensure_ascii=False)}")
            async with httpx.AsyncClient() as client:
                response = await client.post(url, headers=headers, json=message)
                logging.info(f"Ответ WABA: {response.status_code} - {response.text}")
                if response.status_code == 200:
                    logging.info(f"Сообщение отправлено: {recipient}")
                    # return
                    return {"success": True, "response": response.json()}
                else:
                    logging.error(f"Ошибка отправки: {response.status_code} - {response.text}")
        except Exception as e:
            logging.error(f"Исключение при отправке: {e}")
        await asyncio.sleep(1)
    logging.error(f"Не удалось отправить сообщение после {max_retries} попыток: {recipient}")
    err = f"Не удалось отправить сообщение после {max_retries} попыток"
    logging.error(f"{err}: {recipient}")
    return {"success": False, "error": err}