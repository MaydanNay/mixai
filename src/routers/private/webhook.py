import os
import json
import hmac
import hashlib
import logging
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query, Header

from src.database.db_queries_bot import bot_db
from src.database.db_connection import db_conn
from src.modules.connections.instagram.fetch_instagram_message import get_message_details
from src.modules.connections.instagram.fetch_instagram_message import get_message_attachments
from src.modules.bot.handler.handler_whatsapp import handler_whatsapp
from src.modules.bot.handler.handler_instagram import handler_instagram
from src.modules.bot.services.user_message_handler import UserMessageHandler, process_callback
from src.modules.connections.instagram.fetch_instagram_profile import fetch_instagram_profile, get_instagram_profile, get_instagram_media

# Глобальный словарь для хранения экземпляров обработчиков по bot_id
_bot_handlers = {}

# Секретный токен, используемый как verify_token для Instagram webhook
SECRET_TOKEN = os.getenv('INSTAGRAM_APP_SECRET')

# Токен доступа для работы с Instagram Graph API
access_token = os.getenv('INSTAGRAM_ACCESS_TOKEN') 
# access_token = "IGAAKi8AS9NYFBZAE96WmRKbG9Odk5pNTNXbE4xak9FYTdxb3BfSENrOUtCNDltYnFQUldpeDBVMU0wZAnYwaUJnNmdqRmNNSHJ6RnNjUW5pTU5nY3FfTzNBVUZAaUlhyRkVhcVNrT2hxamRCRHlhWWduYnNn"
# access_token = "IGAAKi8AS9NYFBZAE1Oc2xxamEzbUpOVHZANYnZAaaFdvMG54Uk4zUERaWDBLNEhMRzQ1T3NOS0pXYmdJbzRpS190ZAFl0UlBxOTE1ZADA5WlI1Ym1lNVc1NTF2R0NoMkd1ZAjB5RVN6bVBUV0REV0RtRFVweXV3"

async def get_bot_handler(bot_id: str, access_token: str) -> UserMessageHandler:
    if bot_id not in _bot_handlers:
        handler = UserMessageHandler(bot_id, process_callback=process_callback, access_token=access_token)
        await handler.start()
        _bot_handlers[bot_id] = handler
    return _bot_handlers[bot_id]


async def save_db(bot_id, business_name, bot_service, customer_id, customer_name):
    try:
        await bot_db.insert_bots(bot_id, business_name, bot_service)
        await bot_db.insert_bot_customers(bot_id, customer_id, customer_name)
    except Exception as bg_task_err:
        logging.error(f"Ошибка сохранения данных пользователя: {bg_task_err}")


# Проверяет подпись X-Hub-Signature-256, если она присутствует
def verify_signature(raw_body: bytes, signature_header: str, secret: str) -> bool:
    computed_hmac = hmac.new(key=secret.encode('utf-8'), msg=raw_body, digestmod=hashlib.sha256).hexdigest()
    expected_signature = f"sha256={computed_hmac}"
    return hmac.compare_digest(expected_signature, signature_header)


# Обновляет данные Instagram в БД
async def update_webhook_instagram_id_by_business_name(business_name: str, webhook_id: str):
    query = """
        UPDATE services.instagram_business
        SET webhook_instagram_id = $1, updated_at = CURRENT_TIMESTAMP
        WHERE business_name = $2;
    """
    await db_conn.execute_query(query, (webhook_id, business_name))


# Вебхук для instagram
def webhook_instagram(private_router: APIRouter):
    @private_router.get('/webhook')
    async def verify_webhook(
        hub_mode: str = Query(..., alias="hub.mode"),
        hub_challenge: str = Query(..., alias="hub.challenge"),
        hub_verify_token: str = Query(..., alias="hub.verify_token")
        ):
        if hub_verify_token != SECRET_TOKEN:
            logging.error("Неверный verify token при верификации")
            return JSONResponse(status_code=403, content={"status": "error", "message": "Неверный verify token"})
        return PlainTextResponse(content=hub_challenge, status_code=200)

    # POST-запрос для получения уведомлений
    @private_router.post('/webhook')
    async def handle_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_hub_signature_256: str = Header(None)
    ):
        raw_body = await request.body()
        try:
            data = json.loads(raw_body)
            logging.info(f"Данные из Instagram: {json.dumps(data, indent=4, ensure_ascii=False)}")
        except Exception as json_err:
            logging.error(f"Ошибка при разборе JSON: {json_err}")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Неверный формат JSON"})

        # Если подпись передана, можно проверить её
        if x_hub_signature_256:
            if not verify_signature(raw_body, x_hub_signature_256, SECRET_TOKEN):
                logging.error("Неверная подпись X-Hub-Signature-256")
                return JSONResponse(status_code=403, content={"status": "error", "message": "Неверная подпись"})

        # Для Instagram API ожидается структура с ключами "object" и "entry"
        if "object" not in data or "entry" not in data:
            logging.error("Некорректный формат данных: отсутствуют 'object' или 'entry'")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Некорректный формат данных"})

        bot_service = data.get("object")
        entry = data.get("entry", [])
        if not entry:
            logging.error("Список entry пуст")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Список entry пуст"})

        entry0 = entry[0]
        bot_id = entry0.get("id")
        messaging_list = entry0.get("messaging", [])
        if not messaging_list:
            logging.error("Список messaging пуст")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Список messaging пуст"})

        messaging0 = messaging_list[0]
        sender_id = messaging0.get("sender", {}).get("id")
        recipient_id = messaging0.get("recipient", {}).get("id")
        timestamp = messaging0.get("timestamp")

        message = messaging0.get("message", {})
        user_message_id = message.get("mid")
        user_message_text = message.get("text")

        reply_to = message.get("reply_to", {})
        attachments = message.get("attachments", [])

        business_info = await get_instagram_profile(access_token, bot_id)
        logging.info(f"get_instagram_profile {business_info}")
        business_name = business_info.get("username")

        # await get_instagram_media(bot_id, access_token)
        data_message_details = await get_message_details(access_token, user_message_id)
        logging.info(f"Данные из get_message_details: {json.dumps(data_message_details, indent=4, ensure_ascii=False)}")

        # Если message содержит флаг is_echo, то это эхо, пропускаем его
        if message.get("is_echo"):
            if business_name:
                try:
                    await update_webhook_instagram_id_by_business_name(business_name, bot_id)
                    await bot_db.insert_bots(bot_id, business_name, bot_service)
                    logging.info("webhook_id сохранен в БД")
                except Exception as e:
                    logging.error(f"Ошибка при обновлении webhook_id: {e}")
            return JSONResponse(status_code=200, content={"status": "success", "message": "Эхо-сообщение пропущено"})

        logging.info(f'{bot_service} поступило сообщение от {sender_id}')
        
        # Получаем информацию о профиле пользователя Instagram
        profile_info = await fetch_instagram_profile(access_token, sender_id)
        user_id = profile_info.get("id")
        user_name = profile_info.get("name")
        username = profile_info.get("username")
        profile_url = profile_info.get("profile_pic")
        follower_count = profile_info.get("follower_count")
        is_user_follow_business = profile_info.get("is_user_follow_business")
        is_business_follow_user = profile_info.get("is_business_follow_user")

        # Определяем обработчик в зависимости от сервиса
        service_handlers = {"instagram": handler_instagram, "whatsapp": handler_whatsapp}

        if bot_service not in service_handlers:
            error_msg = f"Неизвестный сервис: {bot_service}"
            logging.error(error_msg)
            return JSONResponse(status_code=400, content={"status": "error", "message": error_msg})

        handler = service_handlers[bot_service]

        # Обрабатываем данные с помощью соответствующего обработчика
        try:
            user_audio_transcription, user_url_image, user_url_share, user_url_story, user_message_id = await handler(sender_id, attachments, reply_to)
        except Exception as handler_err:
            logging.error(f"Ошибка обработки данных сервисом {bot_service}: {handler_err}")
            return JSONResponse(status_code=500, content={"status": "error", "message": f"Ошибка {handler}: {handler_err}"})

        data_message_attachments = await get_message_attachments(access_token, user_message_id)
        logging.info(f"Данные из get_message_attachments: {json.dumps(data_message_attachments, indent=4, ensure_ascii=False)}")
        
        # Сохраняем данные в БД
        background_tasks.add_task(save_db, bot_id, business_name, bot_service, sender_id, user_name)

        # Получаем или создаем обработчик для данного bot_id и добавляем сообщение
        try:
            bot_handler = await get_bot_handler(bot_id, access_token)
            await bot_handler.add_message(
                user_id, user_message_text, user_audio_transcription, 
                user_url_image, user_url_share, user_url_story, user_message_id
            )
        except Exception as add_msg_err:
            logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
            return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})

        return JSONResponse(status_code=200, content={"status": "success", "message": "Сообщение добавлено в пакет"})
