import os
import json
import hmac
import httpx
import hashlib
import logging
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi import APIRouter, Request, BackgroundTasks, Query, Header

from src.database.db_queries_bot import bot_db
from src.database.db_connection import db_conn
from src.modules.bot.services.user_message_handler import UserMessageHandler, process_callback

# Глобальный словарь для хранения экземпляров обработчиков по bot_id
_bot_handlers = {}

# Секретный токен, используемый как verify_token для Instagram webhook
SECRET_TOKEN = os.getenv('SECRET_TOKEN')

# Токен доступа для работы с Instagram Graph API
access_token = INSTAGRAM_ACCESS_TOKEN = os.getenv('INSTAGRAM_ACCESS_TOKEN')

async def get_bot_handler(bot_id: str) -> UserMessageHandler:
    if bot_id not in _bot_handlers:
        handler = UserMessageHandler(bot_id, batch_timeout=7, process_callback=process_callback)
        await handler.start()
        _bot_handlers[bot_id] = handler
    return _bot_handlers[bot_id]


async def save_db(bot_id, bot_name, bot_service, user_id, user_name):
    try:
        await bot_db.insert_bots(bot_id, bot_name, bot_service)
    except Exception as db_err:
        logging.error(f"Ошибка сохранения данных бота: {db_err}")
    try:
        await bot_db.insert_bot_users(bot_id, user_id, user_name)
    except Exception as bg_task_err:
        logging.error(f"Ошибка сохранения данных пользователя: {bg_task_err}")


def verify_signature(raw_body: bytes, signature_header: str, secret: str) -> bool:
    """
    Проверяет подпись X-Hub-Signature-256, если она присутствует.
    """
    computed_hmac = hmac.new(key=secret.encode('utf-8'), msg=raw_body, digestmod=hashlib.sha256).hexdigest()
    expected_signature = f"sha256={computed_hmac}"
    return hmac.compare_digest(expected_signature, signature_header)


async def fetch_instagram_profile(access_token: str, user_id: str) -> dict:
    """
    Получает информацию о профиле пользователя Instagram по идентификатору пользователя.
    """
    url = f"https://graph.instagram.com/v22.0/{user_id}"
    params = {
        "fields": "name,username,profile_pic,follower_count,is_user_follow_business,is_business_follow_user",
        "access_token": access_token
    }
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params)
        if response.status_code == 200:
            profile_data = response.json()
            logging.info(f"Получена информация о профиле пользователя {user_id}: {profile_data}")
            return profile_data
        else:
            logging.error(f"Ошибка получения профиля для {user_id}: {response.status_code} {response.text}")
            return {}
    except Exception as e:
        logging.error(f"Исключение при получении профиля пользователя {user_id}: {e}")
        return {}


async def update_webhook_instagram_id_by_business_name(business_name: str, webhook_id: str):
    query = """
    UPDATE meta.instagram_business
    SET webhook_instagram_id = $1,
        updated_at = CURRENT_TIMESTAMP
    WHERE business_name = $2;
    """
    await db_conn.execute_query(query, (webhook_id, business_name))


def webhook_instagram(private_router: APIRouter):
    # GET-запрос для верификации подписки от Instagram
    @private_router.get('/webhook-instagram')
    async def verify_webhook(
        hub_mode: str = Query(..., alias="hub.mode"),
        hub_challenge: str = Query(..., alias="hub.challenge"),
        hub_verify_token: str = Query(..., alias="hub.verify_token")
    ):
        if hub_verify_token != SECRET_TOKEN:
            logging.error("Неверный verify token при верификации")
            return JSONResponse(status_code=403, content={"status": "error", "message": "Неверный verify token"})
        return PlainTextResponse(content=hub_challenge, status_code=200)

    # POST-запрос для получения уведомлений от Instagram
    @private_router.post('/webhook-instagram')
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

        # Если подпись передана, можно проверить её (закомментировано, если не требуется)
        # if x_hub_signature_256:
        #     if not verify_signature(raw_body, x_hub_signature_256, SECRET_TOKEN):
        #         logging.error("Неверная подпись X-Hub-Signature-256")
        #         return JSONResponse(status_code=403, content={"status": "error", "message": "Неверная подпись"})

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
        business_info = await fetch_instagram_profile(bot_id)
        if business_info:
            business_name = business_info.get("username")
            # Обновляем запись в таблице, сопоставляя по business_name
            await update_webhook_instagram_id_by_business_name(business_name, bot_id)

        messaging_list = entry0.get("messaging", [])
        if not messaging_list:
            logging.error("Список messaging пуст")
            return JSONResponse(status_code=400, content={"status": "error", "message": "Список messaging пуст"})

        messaging0 = messaging_list[0]
        sender_id = messaging0.get("sender", {}).get("id")
        timestamp = messaging0.get("timestamp")
        message = messaging0.get("message", {})
        user_message_id = message.get("mid")
        user_text_message = message.get("text")
        
        # Если message содержит флаг is_echo, то сообщение отправлено ботом, пропускаем его
        if message.get("is_echo"):
            logging.info("Эхо-сообщение, обработка пропущена.")
            return JSONResponse(status_code=200, content={"status": "success", "message": "Эхо-сообщение пропущено"})

        # Дополнительная проверка: если sender.id совпадает с bot_id, пропускаем
        if sender_id == bot_id:
            logging.info("Сообщение от бота, обработка пропущена.")
            return JSONResponse(status_code=200, content={"status": "success", "message": "Сообщение от бота пропущено"})

        logging.info(f'{bot_service} поступило сообщение от {sender_id}')
        
        # Получаем информацию о профиле пользователя Instagram
        profile_info = await fetch_instagram_profile(sender_id)
        logging.info(profile_info)

        # Пример значений, если они отсутствуют
        bot_name = ""
        user_name = ""
        user_url_image = None
        user_url_share = None
        user_url_story = None
        user_audio_transcription = None

        # Сохраняем данные в БД
        background_tasks.add_task(save_db, bot_id, bot_name, bot_service, sender_id, user_name)

        # Получаем или создаем обработчик для данного bot_id и добавляем сообщение
        try:
            bot_handler = await get_bot_handler(bot_id)
            await bot_handler.add_message(
                sender_id, user_text_message, user_audio_transcription, 
                user_url_image, user_url_share, user_url_story, user_message_id
            )
        except Exception as add_msg_err:
            logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
            return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})

        return JSONResponse(status_code=200, content={"status": "success", "message": "Сообщение добавлено в пакет"})
