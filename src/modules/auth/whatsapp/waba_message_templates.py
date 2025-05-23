import os
import json 
import logging
import aiohttp

from src.modules.auth.utils.retry import make_api_call

WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")

async def upload_media(waba_id: str, media_file: bytes, media_type: str) -> str:
    """Загрузка медиа-файла и получение handle."""
    url = f"https://graph.facebook.com/v22.0/993667597882571/media"
    headers = {"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"}
    form_data = aiohttp.FormData()
    form_data.add_field("file", media_file, content_type=media_type)
    form_data.add_field("messaging_product", "whatsapp")
    logging.info(f"Загрузка медиа на {url}, тип: {media_type}, размер файла: {len(media_file)} байт")
    async with aiohttp.ClientSession() as session:
        async with session.post(url, headers=headers, data=form_data) as response:
            response_text = await response.text()
            logging.info(f"Ответ сервера: {response.status} {response_text}")
            if response.status == 200:
                result = await response.json()
                return result["id"]
            else:
                raise Exception(f"Ошибка загрузки медиа: {response.status} {response_text}")

async def create_message_templates(
    waba_id: str,
    name_templates: str,
    language_templates: str,
    body_text: str,
    category: str = "marketing",
    header_format: str = "NONE",
    header_text: str | None = None,
    header_media: bytes | None = None,
    footer_text: str | None = None,
    button_data: list[dict] = []
):
    url = f"https://graph.facebook.com/v22.0/{waba_id}/message_templates"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"
    }

    components = []

    # Обработка заголовка
    if header_format == "TEXT" and header_text:
        components.append({
            "type": "HEADER",
            "format": "TEXT",
            "text": header_text
        })
    elif header_format in ["IMAGE", "VIDEO", "DOCUMENT"]:
        if not header_media:
            raise ValueError(f"Медиа-файл обязателен для заголовка формата {header_format}")
        media_type_dict = {
            "IMAGE": ["image/jpeg", "image/png"],
            "VIDEO": ["video/mp4"],
            "DOCUMENT": ["application/pdf"]
        }.get(header_format)
        media_type = media_type_dict[0]
        media_handle = await upload_media(waba_id, header_media, media_type)
        components.append({
            "type": "HEADER",
            "format": header_format,
            "example": {"header_handle": [media_handle]}
        })

    # Добавляем BODY (обязательный компонент)
    components.append({
        "type": "BODY",
        "text": body_text
    })

    # Добавляем FOOTER, если задан
    if footer_text:
        components.append({
            "type": "FOOTER",
            "text": footer_text
        })

    # Обработка кнопок
    buttons = []
    for btn in button_data:
        btn_type = btn.get("type")
        btn_text = btn.get("text")
        btn_extra = btn.get("extra")
        if btn_type == "QUICK_REPLY":
            buttons.append({"type": "QUICK_REPLY", "text": btn_text})
        elif btn_type == "URL":
            buttons.append({"type": "URL", "text": btn_text, "url": btn_extra})
        elif btn_type == "PHONE_NUMBER":
            buttons.append({"type": "PHONE_NUMBER", "text": btn_text, "phone_number": btn_extra})
    if buttons:
        components.append({
            "type": "BUTTONS",
            "buttons": buttons
        })

    # Финальный payload
    payload = {
        "name": name_templates,
        "language": language_templates,
        "category": category,
        "components": components
    }

    # Логирование payload перед отправкой
    logging.info(f"Отправка payload: {json.dumps(payload, indent=2)}")

    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload, headers=headers) as response:
            if response.status == 200:
                result = await response.json()
                logging.info(f"Шаблон '{name_templates}' успешно создан: {result}")
                return result
            else:
                error = await response.text()
                logging.error(f"Ошибка создания шаблона: {response.status} {error}")
                return {"error": error}
            
# async def upload_media(waba_id: str, media_file: bytes, media_type: str) -> str:
#     """Загрузка медиа-файла и получение handle."""
#     url = f"https://graph.facebook.com/v22.0/{waba_id}/media"
#     headers = {"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"}
#     form_data = aiohttp.FormData()
#     form_data.add_field("file", media_file, content_type=media_type)
#     form_data.add_field("messaging_product", "whatsapp")
#     logging.info(f"Загрузка медиа на {url}, тип: {media_type}, размер файла: {len(media_file)} байт")
#     async with aiohttp.ClientSession() as session:
#         async with session.post(url, headers=headers, data=form_data) as response:
#             response_text = await response.text()
#             logging.info(f"Ответ сервера: {response.status} {response_text}")
#             if response.status == 200:
#                 result = await response.json()
#                 return result["id"]
#             else:
#                 raise Exception(f"Ошибка загрузки медиа: {response.status} {response_text}")

# async def create_message_templates(
#     waba_id: str,
#     name_templates: str,
#     language_templates: str,
#     body_text: str,
#     category: str = "marketing",
#     header_format: str = "NONE",
#     header_text: str | None = None,
#     header_media: bytes | None = None,
#     footer_text: str | None = None,
#     button_data: list[dict] = []
# ):
#     url = f"https://graph.facebook.com/v22.0/{waba_id}/message_templates"
#     headers = {
#         "Content-Type": "application/json",
#         "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"
#     }

#     components = []

#     # Обработка заголовка
#     if header_format == "TEXT" and header_text:
#         components.append({
#             "type": "HEADER",
#             "format": "TEXT",
#             "text": header_text
#         })
#     elif header_format in ["IMAGE", "VIDEO", "DOCUMENT"] and header_media:
#         media_type = {
#             "IMAGE": "image/jpeg", "IMAGE": "image/png",
#             "VIDEO": "video/mp4",
#             "DOCUMENT": "application/pdf"
#         }.get(header_format)
#         media_handle = await upload_media(waba_id, header_media, media_type)
#         components.append({
#             "type": "HEADER",
#             "format": header_format,
#             "example": {"header_handle": [media_handle]}
#         })

#     # Добавляем BODY (обязательный компонент)
#     components.append({
#         "type": "BODY",
#         "text": body_text
#     })

#     # Добавляем FOOTER, если задан
#     if footer_text:
#         components.append({
#             "type": "FOOTER",
#             "text": footer_text
#         })

#     # Обработка кнопок
#     buttons = []
#     for btn in button_data:
#         btn_type = btn.get("type")
#         btn_text = btn.get("text")
#         btn_extra = btn.get("extra")
#         if btn_type == "QUICK_REPLY":
#             buttons.append({"type": "QUICK_REPLY", "text": btn_text})
#         elif btn_type == "URL":
#             buttons.append({"type": "URL", "text": btn_text, "url": btn_extra})
#         elif btn_type == "PHONE_NUMBER":
#             buttons.append({"type": "PHONE_NUMBER", "text": btn_text, "phone_number": btn_extra})
#     if buttons:
#         components.append({
#             "type": "BUTTONS",
#             "buttons": buttons
#         })

#     # Финальный payload
#     payload = {
#         "name": name_templates,
#         "language": language_templates,
#         "category": category,
#         "components": components
#     }

#     async with aiohttp.ClientSession() as session:
#         async with session.post(url, json=payload, headers=headers) as response:
#             if response.status == 200:
#                 result = await response.json()
#                 logging.info(f"Шаблон '{name_templates}' успешно создан: {result}")
#                 return result
#             else:
#                 error = await response.text()
#                 logging.error(f"Ошибка создания шаблона: {response.status} {error}")
#                 return {"error": error}
            


async def get_message_templates(waba_id):
    """Получение шаблонов сообщений."""
    user_message_templates = await make_api_call(
        url=f"https://graph.facebook.com/v22.0/{waba_id}/message_templates",
        params={
            "fields": "language,name,rejected_reason,status,category,sub_category,last_updated_time,components,quality_score",
            "limit": 50,
            "access_token": WHATSAPP_ACCESS_TOKEN})
    logging.info(f"\nПолучены шаблоны сообщений: {json.dumps(user_message_templates, indent=4, ensure_ascii=False)}\n")
    return user_message_templates


async def delete_message_templates(waba_business_id: str, name_templates: str):
    """Удаление шаблонов сообщений."""
    url = f"https://graph.facebook.com/v22.0/{waba_business_id}/message_templates?name={name_templates}"
    headers = {"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"}
    async with aiohttp.ClientSession() as session:
        async with session.delete(url, headers=headers) as response:
            if response.status == 200:
                result = await response.json()
                logging.info(f"Шаблон '{name_templates}' удален: {result}")
                return result
            else:
                error = await response.text()
                logging.error(f"Ошибка удаления шаблона: {response.status} {error}")
                return {"error": error}