import os
import json
import hmac
import hashlib
import logging
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query, Header

from src.database.db_queries_bot import bot_db
from src.database.db_connection import db_conn
from src.modules.bots.handler.handler_whatsapp import handler_whatsapp
from src.modules.bots.handler.handler_instagram import handler_instagram
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback
from src.modules.auth.instagram.fetch_instagram.fetch_instagram_profile import fetch_instagram_profile, get_instagram_profile, get_instagram_media

# Глобальный словарь для хранения экземпляров обработчиков по agent_id
_bot_handlers = {}

# Секретный токен, используемый как verify_token для Instagram webhook
VERIFY_TOKEN = os.getenv('VERIFY_TOKEN')
INSTAGRAM_APP_SECRET = os.getenv('INSTAGRAM_APP_SECRET')

# Токен доступа для работы с Instagram Graph API
ACCESS_TOKEN = os.getenv('INSTAGRAM_ACCESS_TOKEN') 
# access_token = "IGAAKi8AS9NYFBZAE96WmRKbG9Odk5pNTNXbE4xak9FYTdxb3BfSENrOUtCNDltYnFQUldpeDBVMU0wZAnYwaUJnNmdqRmNNSHJ6RnNjUW5pTU5nY3FfTzNBVUZAaUlhyRkVhcVNrT2hxamRCRHlhWWduYnNn"
# access_token = "IGAAKi8AS9NYFBZAE1Oc2xxamEzbUpOVHZANYnZAaaFdvMG54Uk4zUERaWDBLNEhMRzQ1T3NOS0pXYmdJbzRpS190ZAFl0UlBxOTE1ZADA5WlI1Ym1lNVc1NTF2R0NoMkd1ZAjB5RVN6bVBUV0REV0RtRFVweXV3"

async def get_bot_handler(agent_id: str, access_token: str, channel) -> UserMessageHandler:
    if agent_id not in _bot_handlers:
        handler = UserMessageHandler(agent_id, process_callback=process_callback, access_token=access_token, channel=channel)
        await handler.start()
        _bot_handlers[agent_id] = handler
    return _bot_handlers[agent_id]

async def save_db(business_account_id, business_name, service, customer_id, customer_name):
    try:
        await bot_db.insert_bots(business_account_id, business_name, service)
        await bot_db.insert_bot_customers(business_account_id, customer_id, customer_name)
    except Exception as bg_task_err:
        logging.error(f"Ошибка сохранения данных пользователя: {bg_task_err}")

def verify_signature(raw_body: bytes, sig_header: str) -> bool:
    """Проверяет HMAC-SHA256 подпись от Instagram Webhook
    """
    if not sig_header:
        return False
    try:
        received = sig_header.split('=', 1)[-1]
    except IndexError:
        return False
    computed = hmac.new(INSTAGRAM_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(received, computed)

# Обновляет данные Instagram в БД
async def update_webhook_instagram_id(business_name: str, webhook_id: str):
    query = """
        UPDATE services.instagram_business
        SET webhook_instagram_id = $1, updated_at = CURRENT_TIMESTAMP
        WHERE business_name = $2;
    """
    await db_conn.execute_query(query, (webhook_id, business_name))


# Вебхук для instagram
def webhook_instagram(private_router: APIRouter):
    @private_router.get('/instagram/webhook')
    async def verify_webhook(
        hub_mode: str  = Query(..., alias='hub.mode'),
        hub_challenge: str = Query(..., alias='hub.challenge'),
        hub_token: str = Query(..., alias='hub.verify_token')
    ):
        if hub_mode == 'subscribe' and hub_token == VERIFY_TOKEN:
            return PlainTextResponse(hub_challenge, status_code=200)
        return PlainTextResponse('Verification token mismatch', status_code=403)

    # POST-запрос для получения уведомлений
    @private_router.post('/instagram/webhook')
    async def handle_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_hub_signature_256: str = Header(None)
    ):
        raw_body = await request.body()

        # Проверяем подпись
        if not verify_signature(raw_body, x_hub_signature_256):
            logging.warning('Неверная подпись X-Hub-Signature-256')
            return JSONResponse(status_code=403, content={"status": "error", "message": "Invalid signature"})
        
        # Пытаемся распарсить JSON
        try:
            data = json.loads(raw_body)
            logging.info(f"Данные из Instagram: {json.dumps(data, indent=4, ensure_ascii=False)}\n\n")

            # 0|mxr-api  | INFO - Данные из Instagram: {
            # 0|mxr-api  |     "object": "instagram",
            # 0|mxr-api  |     "entry": [
            # 0|mxr-api  |         {
            # 0|mxr-api  |             "time": 1746836076448,
            # 0|mxr-api  |             "id": "17841469658549096",
            # 0|mxr-api  |             "messaging": [
            # 0|mxr-api  |                 {
            # 0|mxr-api  |                     "sender": {
            # 0|mxr-api  |                         "id": "886572386616956"
            # 0|mxr-api  |                     },
            # 0|mxr-api  |                     "recipient": {
            # 0|mxr-api  |                         "id": "17841469658549096"
            # 0|mxr-api  |                     },
            # 0|mxr-api  |                     "timestamp": 1746836075978,
            # 0|mxr-api  |                     "message": {
            # 0|mxr-api  |                         "mid": "aWdfZAG1faXRlbToxOklHTWVzc2FnZAUlEOjE3ODQxNDY5NjU4NTQ5MDk2OjM0MDI4MjM2Njg0MTcxMDMwMTI0NDI3NjIyMDU0NTcyMzQwNzgxNzozMjIyMzQzODAzMjI5OTczNDE4MzExMzMwMzEyNDg2OTEyMAZDZD",
            # 0|mxr-api  |                         "text": "а"
            # 0|mxr-api  |                     }
            # 0|mxr-api  |                 }
            # 0|mxr-api  |             ]
            # 0|mxr-api  |         }
            # 0|mxr-api  |     ]
            # 0|mxr-api  | }

            # 0|mxr-api  | INFO - Данные из Instagram: {
            # 0|mxr-api  |     "object": "instagram",
            # 0|mxr-api  |     "entry": [
            # 0|mxr-api  |         {
            # 0|mxr-api  |             "time": 1746836084447,
            # 0|mxr-api  |             "id": "17841469658549096",
            # 0|mxr-api  |             "messaging": [
            # 0|mxr-api  |                 {
            # 0|mxr-api  |                     "sender": {
            # 0|mxr-api  |                         "id": "17841469658549096"
            # 0|mxr-api  |                     },
            # 0|mxr-api  |                     "recipient": {
            # 0|mxr-api  |                         "id": "886572386616956"
            # 0|mxr-api  |                     },
            # 0|mxr-api  |                     "timestamp": 1746836084244,
            # 0|mxr-api  |                     "message": {
            # 0|mxr-api  |                         "mid": "aWdfZAG1faXRlbToxOklHTWVzc2FnZAUlEOjE3ODQxNDY5NjU4NTQ5MDk2OjM0MDI4MjM2Njg0MTcxMDMwMTI0NDI3NjIyMDU0NTcyMzQwNzgxNzozMjIyMzQzODE4NDc3NDU4MDg0NDgwNDcyMjMwNzEwNDc2OAZDZD",
            # 0|mxr-api  |                         "text": "Если у тебя есть вопрос или тема для обсуждения, просто напиши! Я здесь, чтобы помочь.",
            # 0|mxr-api  |                         "is_echo": true
            # 0|mxr-api  |                     }
            # 0|mxr-api  |                 }
            # 0|mxr-api  |             ]
            # 0|mxr-api  |         }
            # 0|mxr-api  |     ]
            # 0|mxr-api  | }
        except Exception as json_err:
            logging.error(f"Ошибка при разборе JSON: {json_err}")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Неверный формат JSON"})

        # Базовая проверка структуры для Instagram API
        if "object" not in data or "entry" not in data:
            logging.error("Некорректный формат данных: отсутствуют 'object' или 'entry'")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Некорректный формат данных"})

        # Определяем канал связи 
        service = data.get("object")

        # Обрабатываем каждую запись
        for entry in data['entry']:
            business_account_id = entry.get('id')
            for msg_event in entry.get('messaging', []):
                sender_id = msg_event.get('sender', {}).get('id')
                message = msg_event.get('message')
                field = 'messages'

                # Обработка входящих сообщений
                if message:
                    # Эхо-сообщение
                    if message.get('is_echo'):
                        username = (await get_instagram_profile(ACCESS_TOKEN, business_account_id)).get('username')
                        if username:
                            background_tasks.add_task(
                                update_webhook_instagram_id,
                                username,
                                business_account_id
                            )
                        continue

                    # Извлечение текста и вложений
                    text_body = message.get('text')
                    attachments = message.get('attachments', [])

                    # Получаем информацию о пользователе
                    profile_info = await fetch_instagram_profile(ACCESS_TOKEN, sender_id)
                    logging.info(f"Данные из fetch_instagram_profile: {json.dumps(profile_info, indent=4, ensure_ascii=False)}\n\n")

                    #  | INFO - Данные из fetch_instagram_profile: {
                    #  |     "name": "Найманов Майдан",
                    #  |     "username": "naymanov.maydan",
                    #  |     "profile_pic": "https://scontent-fra5-1.cdninstagram.com/v/t51.2885-19/365472106_274105611911931_1116080113439369313_n.jpg?stp=dst-jpg_s206x206_tt6&_nc_cat=102&ccb=7-5&_nc_sid=bf7eb4&_nc_ohc=G2mnUB5r8UoQ7kNvwE26h_Z&_nc_oc=AdlD8owbcWxwUaOPgHBntRnbiUB2srG2WIrB4-BUfOYQXRTuJRC-0t9-QXZPh4qxtXGjdcrfpmd4SroLzGmkOmLX&_nc_zt=24&_nc_ht=scontent-fra5-1.cdninstagram.com&edm=ALmAK4EEAAAA&oh=00_AfLdFlkpQaWsenf6BWTVIrkaKI6T9LZmKCwPKv2mcPo-4w&oe=68245D42",
                    #  |     "follower_count": 145,
                    #  |     "is_user_follow_business": true,
                    #  |     "is_business_follow_user": false,
                    #  |     "id": "886572386616956"
                    #  | }
                    user_name = profile_info.get('name')

                    # Асинхронная обработка
                    try:
                        audio, img_url, share_url, story_url, reply_id = await handler_instagram(
                            sender_id, attachments, message.get('reply_to', {})
                        )
                    except Exception as e:
                        logging.error(f"Handler error: {e}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Handler error"})

                    # Сохраняем данные в БД
                    background_tasks.add_task(
                        save_db,
                        business_account_id,
                        profile_info.get('username'),
                        service,
                        sender_id,
                        user_name
                    )

                    # Передаём сообщение в пакет обработчику диалога
                    try:
                        bot_handler = await get_bot_handler(business_account_id, ACCESS_TOKEN, service)
                        await bot_handler.add_message(
                            sender_id, text_body, audio, 
                            img_url, share_url, story_url, reply_id
                        )
                    except Exception as add_msg_err:
                        logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
                        return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})








        # agent_service = data.get("object")
        # entry = data.get("entry", [])
        # if not entry:
        #     logging.error("Список entry пуст")
        #     return JSONResponse(status_code=400, content={"status": "error", "message": "Список entry пуст"})

        # entry0 = entry[0]
        # agent_id = entry0.get("id")
        # messaging_list = entry0.get("messaging", [])
        # if not messaging_list:
        #     logging.error("Список messaging пуст")
        #     return JSONResponse(status_code=400, content={"status": "error", "message": "Список messaging пуст"})

        # messaging0 = messaging_list[0]
        # sender_id = messaging0.get("sender", {}).get("id")
        # recipient_id = messaging0.get("recipient", {}).get("id")
        # timestamp = messaging0.get("timestamp")

        # message = messaging0.get("message", {})
        # user_message_id = message.get("mid")
        # user_message_text = message.get("text")

        # reply_to = message.get("reply_to", {})
        # attachments = message.get("attachments", [])

        # business_info = await get_instagram_profile(ACCESS_TOKEN, agent_id)
        # logging.info(f"get_instagram_profile {business_info}")
        # business_name = business_info.get("username")

        # # await get_instagram_media(agent_id, access_token)

        # # Если message содержит флаг is_echo, то это эхо, пропускаем его
        # if message.get("is_echo"):
        #     if business_name:
        #         try:
        #             await update_webhook_instagram_id(business_name, agent_id)
        #             await bot_db.insert_bots(agent_id, business_name, agent_service)
        #             logging.info("webhook_id сохранен в БД")
        #         except Exception as e:
        #             logging.error(f"Ошибка при обновлении webhook_id: {e}")
        #     return JSONResponse(status_code=200, content={"status": "success", "message": "Эхо-сообщение пропущено"})

        # logging.info(f'{agent_service} поступило сообщение от {sender_id}')
        
        # # Получаем информацию о профиле пользователя Instagram
        # profile_info = await fetch_instagram_profile(ACCESS_TOKEN, sender_id)
        # user_id = profile_info.get("id")
        # user_name = profile_info.get("name")
        # username = profile_info.get("username")
        # profile_url = profile_info.get("profile_pic")
        # follower_count = profile_info.get("follower_count")
        # is_user_follow_business = profile_info.get("is_user_follow_business")
        # is_business_follow_user = profile_info.get("is_business_follow_user")

        # # Определяем обработчик в зависимости от сервиса
        # service_handlers = {"instagram": handler_instagram, "whatsapp_business_account": handler_whatsapp}

        # if agent_service not in service_handlers:
        #     error_msg = f"Неизвестный сервис: {agent_service}"
        #     logging.error(error_msg)
        #     return JSONResponse(status_code=400, content={"status": "error", "message": error_msg})

        # handler = service_handlers[agent_service]

        # # Обрабатываем данные с помощью соответствующего обработчика
        # try:
        #     user_audio_transcription, user_url_image, user_url_share, user_url_story, user_reply_to_message_id = await handler(sender_id, attachments, reply_to)
        # except Exception as handler_err:
        #     logging.error(f"Ошибка обработки данных сервисом {agent_service}: {handler_err}")
        #     return JSONResponse(status_code=500, content={"status": "error", "message": f"Ошибка {handler}: {handler_err}"})

        # # Сохраняем данные в БД
        # background_tasks.add_task(save_db, agent_id, business_name, agent_service, sender_id, user_name)

        return JSONResponse(status_code=200, content={"status": "success", "message": "Сообщение добавлено в пакет"})
