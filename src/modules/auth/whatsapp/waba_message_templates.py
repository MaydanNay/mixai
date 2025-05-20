import os
import json 
import logging
import aiohttp

from src.modules.auth.utils.retry import make_api_call

WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")

# async def create_message_templates(
#     waba_business_id: str,
#     access_token: str,
#     name_templates: str,
#     language_templates: str,
#     category: str,
#     header_format: str,
#     header_text: str | None,
#     body_text: str,
#     footer_text: str | None
# ):
#     url = f"https://graph.facebook.com/v22.0/{waba_business_id}/message_templates"
#     headers = {
#         "Content-Type": "application/json",
#         "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"
#     }

#     # 1. Формируем список компонентов динамически
#     components = []

#     # 2. Добавляем HEADER, если передан непустой header_text
#     if header_text:
#         # Если нужен текстовый заголовок
#         components.append({
#             "type": "HEADER",
#             "format": header_format,
#             "text": header_text,
#         })

#     # 3. Добавляем BODY (обязательный компонент)
#     components.append({
#         "type": "BODY",
#         "text": body_text,
#     })

#     # 4. Добавляем FOOTER, если передан непустой footer_text
#     if footer_text:
#         components.append({
#             "type": "FOOTER",
#             "text": footer_text
#         })

#     # 5. Собираем финальный payload
#     payload = {
#         "name": name_templates,
#         "language": language_templates,
#         "category": category,
#         "components": components
#     }

#     # 6. Отправляем запрос к API WhatsApp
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


import os
import json 
import logging
import aiohttp

from src.modules.auth.utils.retry import make_api_call

WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")

async def create_message_templates(
    waba_business_id: str,
    access_token: str,
    name_templates: str,
    language_templates: str,
    category: str,
    body_text: str,
    header_format: str = "NONE",
    header_text: str | None = None,
    footer_text: str | None = None,
    button1_text: str | None = None,
    button2_text: str | None = None,
    button3_text: str | None = None
):
    url = f"https://graph.facebook.com/v22.0/{waba_business_id}/message_templates"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"
    }

    # Формируем список компонентов динамически
    components = []

    # Добавляем HEADER, если header_format — "TEXT" и header_text задан
    if header_format == "TEXT" and header_text:
        components.append({
            "type": "HEADER",
            "format": "TEXT",
            "text": header_text
        })

    # Добавляем BODY (обязательный компонент)
    components.append({
        "type": "BODY",
        "text": body_text
    })

    # Добавляем FOOTER, если footer_text задан
    if footer_text:
        components.append({
            "type": "FOOTER",
            "text": footer_text
        })

    # Собираем кнопки, если указаны
    buttons = []
    for btn_text in [button1_text, button2_text, button3_text]:
        if btn_text:
            buttons.append({
                "type": "QUICK_REPLY",
                "text": btn_text
            })
    if buttons:
        components.append({
            "type": "BUTTONS",
            "buttons": buttons
        })

    # Собираем финальный payload
    payload = {
        "name": name_templates,
        "language": language_templates,
        "category": category,
        "components": components
    }

    # Отправляем запрос к API WhatsApp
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
            




async def get_message_templates(waba_id, access_token):
    """Получение шаблонов сообщений"""
    user_message_templates = await make_api_call(
        url=f"https://graph.facebook.com/v22.0/{waba_id}/message_templates",
        params={
            "fields": "language,name,rejected_reason,status,category,sub_category,last_updated_time,components,quality_score",
            "limit": 50,
            "access_token": access_token})
    logging.info(f"\nПолучены шаблоны сообщений: {json.dumps(user_message_templates, indent=4, ensure_ascii=False)}\n")


async def read_message_templates(waba_business_id: str, access_token: str):
    url = f"https://graph.facebook.com/v22.0/{waba_business_id}/message_templates"
    headers = {"Authorization": f"Bearer {access_token}"}
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            if response.status == 200:
                result = await response.json()
                logging.info(f"Шаблоны получены: {result}")
                return result
            else:
                error = await response.text()
                logging.error(f"Ошибка получения шаблонов: {response.status} {error}")
                return {"error": error}

# 0|mxr-api  | INFO - Получен Business Manager ID: [
# 0|mxr-api  |     {
# 0|mxr-api  |         "id": "1408406193398688",
# 0|mxr-api  |         "name": "MixNet",
# 0|mxr-api  |         "owner_business_info": {
# 0|mxr-api  |             "name": "♰",
# 0|mxr-api  |             "id": "993667597882571"
# 0|mxr-api  |         }
# 0|mxr-api  |     },
# 0|mxr-api  |     {
# 0|mxr-api  |         "id": "1088046346496287",
# 0|mxr-api  |         "name": "Maydan",
# 0|mxr-api  |         "owner_business_info": {
# 0|mxr-api  |             "name": "♰",
# 0|mxr-api  |             "id": "993667597882571"
# 0|mxr-api  |         }
# 0|mxr-api  |     }
# 0|mxr-api  | ]

async def delete_message_templates(waba_business_id: str, access_token: str, name_templates: str):
    url = f"https://graph.facebook.com/v22.0/{waba_business_id}/message_templates?name={name_templates}"
    headers = {"Authorization": f"Bearer {access_token}"}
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