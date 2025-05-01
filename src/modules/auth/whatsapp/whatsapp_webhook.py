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
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# Глобальный словарь для хранения экземпляров обработчиков по bot_id
_bot_handlers = {}

APP_SECRET   = os.getenv("META_APP_SECRET")
VERIFY_TOKEN = os.getenv("SECRET_TOKEN")
ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")


def verify_signature(raw_body: bytes, sig_header: str) -> bool:
    """Вычисляет HMAC-SHA256(raw_body, APP_SECRET) и сравнивает
    с заголовком вида "sha256=<hexdigest>"
    """
    if not sig_header:
        return False
    received = sig_header.split("=", 1)[-1]
    computed = hmac.new(APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(received, computed)

async def get_bot_handler(business_account_id: str, channel: str, phone_number_id: str):
    if business_account_id not in _bot_handlers:
        handler = UserMessageHandler(
            business_account_id,
            process_callback=process_callback,
            access_token=ACCESS_TOKEN,
            channel=channel,
            phone_number_id=phone_number_id
        )
        await handler.start()
        _bot_handlers[business_account_id] = handler
    return _bot_handlers[business_account_id]

async def save_db(bot_id, business_name, bot_service, customer_id, customer_name):
    try:
        await bot_db.insert_bots(bot_id, business_name, bot_service)
        await bot_db.insert_bot_customers(bot_id, customer_id, customer_name)
    except Exception as e:
        logging.error(f"DB save error: {e}")

async def update_webhook_whatsapp_id_by_business_name(whatsapp_id: str, business_name: str):
    query = """
        UPDATE services.whatsapp_business
        SET webhook_whatsapp_id = $1, updated_at = CURRENT_TIMESTAMP
        WHERE business_name = $2;
    """
    await db_conn.execute_query(query, (whatsapp_id, business_name))

def webhook_whatsapp(private_router: APIRouter):
    @private_router.get("/whatsapp/business/webhook")
    async def verify_webhook(
        hub_mode: str  = Query(..., alias="hub.mode"),
        hub_challenge: str = Query(..., alias="hub.challenge"),
        hub_token: str = Query(..., alias="hub.verify_token")
    ):
        # Проверяем режим и токен подписки :contentReference[oaicite:6]{index=6}
        if hub_mode == "subscribe" and hub_token == VERIFY_TOKEN:
            return PlainTextResponse(hub_challenge, status_code=200)
        return PlainTextResponse("Verification token mismatch", status_code=403)
    
    # POST-запрос для получения уведомлений
    @private_router.post("/whatsapp/business/webhook")
    async def handle_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_hub_signature_256: str = Header(None, alias="X-Hub-Signature-256")
    ):
        raw_body = await request.body()

        # Верификация подписи перед разбором тела :contentReference[oaicite:7]{index=7}
        if not verify_signature(raw_body, x_hub_signature_256):
            logging.warning("Invalid signature")
            return JSONResponse(403, {"status": "error", "message": "Invalid signature"})

        try:
            data = json.loads(raw_body)
        except json.JSONDecodeError as e:
            logging.error(f"JSON parse error: {e}")
            return JSONResponse(400, {"status": "error", "message": "Invalid JSON"})

        # Структура: {object, entry: [{id, changes: [...]}, ...]} :contentReference[oaicite:8]{index=8}
        if data.get("object") != "whatsapp_business_account" or not data.get("entry"):
            return JSONResponse(400, {"status": "error", "message": "Bad payload structure"})

        for entry in data["entry"]:
            wa_account_id = entry.get("id")
            for change in entry.get("changes", []):
                field = change.get("field")
                value = change.get("value", {})
                metadata = value.get("metadata", {})

                # Общие данные
                display_phone = metadata.get("display_phone_number")
                phone_id      = metadata.get("phone_number_id")
                product       = value.get("messaging_product")

                # События с сообщениями
                if field == "messages":
                    contacts = value.get("contacts", [])
                    msgs     = value.get("messages", [])
                    if not contacts or not msgs:
                        continue

                    contact = contacts[0]
                    customer_id   = contact.get("wa_id")
                    customer_name = contact.get("profile", {}).get("name")

                    msg = msgs[0]
                    if msg.get("is_echo"):
                        # Обновление webhook_id при эхо-сообщении :contentReference[oaicite:9]{index=9}
                        await update_webhook_whatsapp_id_by_business_name(wa_account_id, display_phone)
                        return JSONResponse(200, {"status": "success", "message": "Echo skipped"})

                    # Детали сообщения
                    from_number = msg.get("from")
                    text_body   = msg.get("text", {}).get("body")
                    attachments = msg.get("image") or msg.get("document") or []
                    # Обработка через handler_whatsapp(...)
                    audio, img_url, share_url, story_url, reply_id = await handler_whatsapp(
                        from_number, attachments, msg.get("reply_to", {})
                    )
                    # Сохраняем в БД асинхронно
                    background_tasks.add_task(
                        save_db,
                        wa_account_id, display_phone, data["object"],
                        from_number, customer_name
                    )
                    # Передаём в пакет обработчику диалогов
                    bot_h = await get_bot_handler(wa_account_id, data["object"], phone_id)
                    await bot_h.add_message(
                        from_number, text_body, audio, img_url,
                        share_url, story_url, reply_id
                    )

                # Статус отправленных сообщений (outbound notifications) :contentReference[oaicite:10]{index=10}
                elif field == "statuses":
                    # Здесь можно обработать delivery/read статусы
                    statuses = value.get("statuses", [])
                    for status in statuses:
                        msg_id = status.get("id")
                        status_type = status.get("status")
                        timestamp = status.get("timestamp")
                        logging.info(f"Message {msg_id} status: {status_type} at {timestamp}")

        return JSONResponse(200, {"status": "success", "message": "Processed"})
