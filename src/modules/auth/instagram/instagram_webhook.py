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

# Глобальный словарь для хранения экземпляров обработчиков по bot_id
_bot_handlers = {}

# Секретный токен, используемый как verify_token для Instagram webhook
VERIFY_TOKEN = os.getenv('SECRET_TOKEN')
META_APP_SECRET = os.getenv('META_APP_SECRET')

# Токен доступа для работы с Instagram Graph API
ACCESS_TOKEN = os.getenv('INSTAGRAM_ACCESS_TOKEN') 
# access_token = "IGAAKi8AS9NYFBZAE96WmRKbG9Odk5pNTNXbE4xak9FYTdxb3BfSENrOUtCNDltYnFQUldpeDBVMU0wZAnYwaUJnNmdqRmNNSHJ6RnNjUW5pTU5nY3FfTzNBVUZAaUlhyRkVhcVNrT2hxamRCRHlhWWduYnNn"
# access_token = "IGAAKi8AS9NYFBZAE1Oc2xxamEzbUpOVHZANYnZAaaFdvMG54Uk4zUERaWDBLNEhMRzQ1T3NOS0pXYmdJbzRpS190ZAFl0UlBxOTE1ZADA5WlI1Ym1lNVc1NTF2R0NoMkd1ZAjB5RVN6bVBUV0REV0RtRFVweXV3"

async def get_bot_handler(bot_id: str, access_token: str, channel) -> UserMessageHandler:
    if bot_id not in _bot_handlers:
        handler = UserMessageHandler(bot_id, process_callback=process_callback, access_token=access_token, channel=channel)
        await handler.start()
        _bot_handlers[bot_id] = handler
    return _bot_handlers[bot_id]


async def save_db(bot_id, business_name, bot_service, customer_id, customer_name):
    try:
        await bot_db.insert_bots(bot_id, business_name, bot_service)
        await bot_db.insert_bot_customers(bot_id, customer_id, customer_name)
    except Exception as bg_task_err:
        logging.error(f"Ошибка сохранения данных пользователя: {bg_task_err}")


# # Проверяет подпись X-Hub-Signature-256, если она присутствует
# def verify_signature(raw_body: bytes, signature_header: str, secret: str) -> bool:
#     computed_hmac = hmac.new(key=secret.encode('utf-8'), msg=raw_body, digestmod=hashlib.sha256).hexdigest()
#     expected_signature = f"sha256={computed_hmac}"
#     return hmac.compare_digest(expected_signature, signature_header)

def verify_signature(raw_body: bytes, sig_header: str) -> bool:
    """Проверяет HMAC-SHA256 подпись от Instagram Webhook
    """
    if not sig_header:
        return False
    try:
        received = sig_header.split('=', 1)[-1]
    except IndexError:
        return False
    computed = hmac.new(META_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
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
            logging.info(f"Данные из Instagram: {json.dumps(data, indent=4, ensure_ascii=False)}")
        except Exception as json_err:
            logging.error(f"Ошибка при разборе JSON: {json_err}")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Неверный формат JSON"})

        # Базовая проверка структуры для Instagram API
        if "object" not in data or "entry" not in data:
            logging.error("Некорректный формат данных: отсутствуют 'object' или 'entry'")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Некорректный формат данных"})

        # Обрабатываем каждую запись
        for entry in data['entry']:
            business_account_id = entry.get('id')
            for msg_event in entry.get('messaging', []):
                sender_id = msg_event.get('sender', {}).get('id')
                message = msg_event.get('message')
                field = 'messages'

                # Если присланы уведомления других типов, могут быть поля 'changes', 'comment', 'mention' и т.д.
                # Здесь можно расширить обработку в зависимости от потребностей

                # Обработка входящих сообщений
                if message:
                    # Эхо-сообщение
                    if message.get('is_echo'):
                        # сохраняем webhook_id при эхо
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
                    user_name = profile_info.get('name')

                    # Выбор обработчика
                    handler = handler_instagram

                    # Асинхронная обработка
                    try:
                        audio, img_url, share_url, story_url, reply_id = await handler(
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
                        'instagram',
                        sender_id,
                        user_name
                    )

                    # Передаём сообщение в пакет обработчику диалога
                    bot_handler = await get_bot_handler(
                        business_account_id, ACCESS_TOKEN, 'instagram'
                    )
                    await bot_handler.add_message(
                        sender_id,
                        text_body,
                        audio,
                        img_url,
                        share_url,
                        story_url,
                        reply_id
                    )











        # bot_service = data.get("object")
        # entry = data.get("entry", [])
        # if not entry:
        #     logging.error("Список entry пуст")
        #     return JSONResponse(status_code=400, content={"status": "error", "message": "Список entry пуст"})

        # entry0 = entry[0]
        # bot_id = entry0.get("id")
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

        # business_info = await get_instagram_profile(ACCESS_TOKEN, bot_id)
        # logging.info(f"get_instagram_profile {business_info}")
        # business_name = business_info.get("username")

        # # await get_instagram_media(bot_id, access_token)

        # # Если message содержит флаг is_echo, то это эхо, пропускаем его
        # if message.get("is_echo"):
        #     if business_name:
        #         try:
        #             await update_webhook_instagram_id(business_name, bot_id)
        #             await bot_db.insert_bots(bot_id, business_name, bot_service)
        #             logging.info("webhook_id сохранен в БД")
        #         except Exception as e:
        #             logging.error(f"Ошибка при обновлении webhook_id: {e}")
        #     return JSONResponse(status_code=200, content={"status": "success", "message": "Эхо-сообщение пропущено"})

        # logging.info(f'{bot_service} поступило сообщение от {sender_id}')
        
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

        # if bot_service not in service_handlers:
        #     error_msg = f"Неизвестный сервис: {bot_service}"
        #     logging.error(error_msg)
        #     return JSONResponse(status_code=400, content={"status": "error", "message": error_msg})

        # handler = service_handlers[bot_service]

        # # Обрабатываем данные с помощью соответствующего обработчика
        # try:
        #     user_audio_transcription, user_url_image, user_url_share, user_url_story, user_reply_to_message_id = await handler(sender_id, attachments, reply_to)
        # except Exception as handler_err:
        #     logging.error(f"Ошибка обработки данных сервисом {bot_service}: {handler_err}")
        #     return JSONResponse(status_code=500, content={"status": "error", "message": f"Ошибка {handler}: {handler_err}"})

        # # Сохраняем данные в БД
        # background_tasks.add_task(save_db, bot_id, business_name, bot_service, sender_id, user_name)

        # # Получаем или создаем обработчик для данного bot_id и добавляем сообщение
        # try:
        #     bot_handler = await get_bot_handler(bot_id, ACCESS_TOKEN, bot_service)
        #     await bot_handler.add_message(
        #         user_id, user_message_text, user_audio_transcription, 
        #         user_url_image, user_url_share, user_url_story, user_reply_to_message_id
        #     )
        # except Exception as add_msg_err:
        #     logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
        #     return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})

        return JSONResponse(status_code=200, content={"status": "success", "message": "Сообщение добавлено в пакет"})
