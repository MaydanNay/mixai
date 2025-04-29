import os
import json
import logging
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query, Header

from src.database.db_queries_bot import bot_db
from src.database.db_connection import db_conn
from src.modules.bots.handler.handler_whatsapp import handler_whatsapp
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# Глобальный словарь для хранения экземпляров обработчиков по bot_id
_bot_handlers = {}

SECRET_TOKEN = os.getenv('SECRET_TOKEN')

# Токен доступа для работы с Instagram Graph API
access_token = os.getenv("WHATSAPP_ACCESS_TOKEN")

async def get_bot_handler(bot_id: str, access_token: str, channel: str, display_phone_number: str) -> UserMessageHandler:
    if bot_id not in _bot_handlers:
        handler = UserMessageHandler(bot_id, process_callback=process_callback, access_token=access_token, channel=channel, display_phone_number=display_phone_number)
        await handler.start()
        _bot_handlers[bot_id] = handler
    return _bot_handlers[bot_id]


async def save_db(bot_id, business_name, bot_service, customer_id, customer_name):
    try:
        await bot_db.insert_bots(bot_id, business_name, bot_service)
        await bot_db.insert_bot_customers(bot_id, customer_id, customer_name)
    except Exception as bg_task_err:
        logging.error(f"Ошибка сохранения данных пользователя: {bg_task_err}")


# Обновляет данные Whatsapp в БД
async def update_webhook_whatsapp_id_by_business_name(whatsapp_id: str, business_name: str):
    query = """
        UPDATE services.whatsapp_business
        SET webhook_whatsapp_id = $1, updated_at = CURRENT_TIMESTAMP
        WHERE business_name = $2;
    """
    await db_conn.execute_query(query, (whatsapp_id, business_name))


# Вебхук для Whatsapp
def webhook_whatsapp(private_router: APIRouter):
    @private_router.get('/whatsapp/business/webhook')
    async def verify_webhook(
        hub_mode: str = Query(..., alias="hub.mode"),
        hub_challenge: str = Query(..., alias="hub.challenge"),
        hub_verify_token: str = Query(..., alias="hub.verify_token")
        ):
        return PlainTextResponse(content=hub_challenge, status_code=200)

    # POST-запрос для получения уведомлений
    @private_router.post('/whatsapp/business/webhook')
    async def handle_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_hub_signature_256: str = Header(None)
    ):
        raw_body = await request.body()
        try:
            data = json.loads(raw_body)
            logging.info(f"Данные из Whatsapp: {json.dumps(data, indent=4, ensure_ascii=False)}")
        except Exception as json_err:
            logging.error(f"Ошибка при разборе JSON: {json_err}")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Неверный формат JSON"})

        # Для Instagram API ожидается структура с ключами "object" и "entry"
        if "object" not in data or "entry" not in data:
            logging.error("Некорректный формат данных: отсутствуют 'object' или 'entry'")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Некорректный формат данных"})

        bot_service = data.get("object")
        entry = data.get("entry", [])[0]
        if not entry:
            logging.error("Список entry пуст")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Список entry пуст"})

        whatsapp_id = entry.get("id")

        # Извлекаем первый change
        change = entry.get("changes", [])[0]
        value = change.get("value", {})

        # Общее
        messaging_product = value.get("messaging_product")
        metadata = value.get("metadata", {})
        display_phone_number = metadata.get("display_phone_number")
        phone_number_id = metadata.get("phone_number_id")
        field = change.get("field")

        # Контакты
        contacts_list = value.get("contacts", [])
        if contacts_list:
            contact = contacts_list[0]
            profile = contact.get("profile", {})
            customer_name = profile.get("name")
            customer_id = contact.get("wa_id")

        # Сообщения
        messages = value.get("messages", [])
        if messages:
            message = messages[0]
            from_number = message.get("from")
            message_id = message.get("id")
            timestamp = message.get("timestamp")
            user_message_type = message.get("type")

            # Текстовые сообщения
            text_obj = message.get("text", {})
            user_message_text = text_obj.get("body")

        reply_to = message.get("reply_to", {})
        attachments = message.get("attachments", [])

        # Если message содержит флаг is_echo, то это эхо, пропускаем его
        if message.get("is_echo"):
            if display_phone_number:
                try:
                    await update_webhook_whatsapp_id_by_business_name(whatsapp_id, display_phone_number)
                    await bot_db.insert_bots(whatsapp_id, display_phone_number, bot_service)
                    logging.info("webhook_id сохранен в БД")
                except Exception as e:
                    logging.error(f"Ошибка при обновлении webhook_id: {e}")
            return JSONResponse(status_code=200, content={"status": "success", "message": "Эхо-сообщение пропущено"})

        logging.info(f'{bot_service} поступило сообщение от {from_number}')

        # Обрабатываем данные с помощью соответствующего обработчика
        try:
            user_audio_transcription, user_url_image, user_url_share, user_url_story, user_reply_to_message_id = await handler_whatsapp(from_number, attachments, reply_to)
        except Exception as handler_err:
            logging.error(f"Ошибка обработки данных сервисом {bot_service}: {handler_err}")
            return JSONResponse(status_code=500, content={"status": "error", "message": f"Ошибка handler_whatsapp: {handler_err}"})

        # Сохраняем данные в БД
        background_tasks.add_task(save_db, whatsapp_id, display_phone_number, bot_service, from_number, customer_name)

        # Получаем или создаем обработчик для данного whatsapp_id и добавляем сообщение
        try:
            bot_handler = await get_bot_handler(whatsapp_id, access_token, bot_service, display_phone_number)
            await bot_handler.add_message(
                from_number, user_message_text, user_audio_transcription, 
                user_url_image, user_url_share, user_url_story, user_reply_to_message_id
            )
        except Exception as add_msg_err:
            logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
            return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})

        return JSONResponse(status_code=200, content={"status": "success", "message": "Сообщение добавлено в пакет"})
