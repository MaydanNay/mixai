import os
import json
import hmac
import hashlib
import logging
from fastapi.responses import PlainTextResponse, JSONResponse
from fastapi import APIRouter, Query, Request, BackgroundTasks, Header, HTTPException

from src.database.db_queries_bot import bot_db
from src.database.db_connection import db_conn
from src.modules.bots.handler.handler_whatsapp import handler_whatsapp
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# Глобальные переменные
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
META_APP_SECRET = os.getenv("META_APP_SECRET")
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_ACCESS_TOKEN="EAAOID8ZBfnYUBOy1M1InidMFujrgZAjInXRHGpyngcm7DkQrqimOf2RL8RDm5WMo1CBGRUnMJ4qeN3rYsMXyJZA8VQkiXfJQBySsZAUIAnAVrMS1MNRAQUZCPVLl59XKyS6agRNm3nhoeWjTCO5ZAxHWZCbPUNwyVRDTxGMp4F69aaWgTSnMXRoVWuwrBoTSqj1"

# Хранилище обработчиков
_bot_handlers = {}

def verify_signature(raw_body: bytes, sig_header: str) -> bool:
    """Сравнивает HMAC-SHA256(raw_body, META_APP_SECRET) с X-Hub-Signature-256.
    """
    if not sig_header:
        return False
    received = sig_header.split("=", 1)[-1]
    expected = hmac.new(META_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(received, expected)

async def get_bot_handler(business_account_id: str, channel: str, phone_number_id: str):
    if business_account_id not in _bot_handlers:
        handler = UserMessageHandler(
            business_account_id,
            process_callback=process_callback,
            access_token=WHATSAPP_ACCESS_TOKEN,
            channel=channel,
            phone_number_id=phone_number_id
        )
        await handler.start()
        _bot_handlers[business_account_id] = handler
    return _bot_handlers[business_account_id]

async def save_db(agent_id, business_name, agent_service, customer_id, customer_name):
    try:
        await bot_db.insert_bots(agent_id, business_name, agent_service)
        await bot_db.insert_bot_customers(agent_id, customer_id, customer_name)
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
        logging.info(f"Webhook verification: mode={hub_mode}, token={hub_token}")
        if hub_mode == "subscribe" and hub_token == VERIFY_TOKEN:
            return PlainTextResponse(hub_challenge, status_code=200)
        raise HTTPException(status_code=403, detail="Verification token mismatch")

    @private_router.post("/whatsapp/business/webhook")
    async def handle_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_hub_signature_256: str = Header(None, alias="X-Hub-Signature-256")
    ):
        # Оптимизируй обновление webhook_whatsapp_id: Возможно, обновлять его только при подписке, а не при каждом эхо-сообщении.

        # Проверка подписи
        raw_body = await request.body()
        if not verify_signature(raw_body, x_hub_signature_256):
            logging.warning("Invalid signature")
            raise HTTPException(status_code=403, detail="Invalid signature")

        # Разбор JSON
        try:
            data = json.loads(raw_body)
            logging.info(json.dumps(data, indent=4, ensure_ascii=False))
        except json.JSONDecodeError as e:
            logging.error(f"JSON parse error: {e}")
            return JSONResponse(content={"status": "error", "message": "Invalid JSON"}, status_code=400)

        # Валидация структуры
        if data.get("object") != "whatsapp_business_account" or not data.get("entry"):
            return JSONResponse(content={"status": "error", "message": "Bad payload structure"}, status_code=400)

        # Обработка каждого entry
        try:
            for entry in data["entry"]:
                wa_account_id = entry.get("id")
                for change in entry.get("changes", []):
                    field = change.get("field")
                    value = change.get("value", {})
                    metadata = value.get("metadata", {})

                    display_phone = metadata.get("display_phone_number")
                    phone_id = metadata.get("phone_number_id")

                    logging.info(f"Received webhook for wa_account_id={wa_account_id}, field={field}")

                    if field == "messages":
                        contacts = value.get("contacts", [])
                        msgs = value.get("messages", [])
                        if not contacts or not msgs:
                            continue

                        contact = contacts[0]
                        customer_id   = contact.get("wa_id")
                        customer_name = contact.get("profile", {}).get("name")

                        msg = msgs[0]
                        if msg.get("is_echo"):
                            await update_webhook_whatsapp_id_by_business_name(wa_account_id, display_phone)
                            return JSONResponse(content={"status": "success", "message": "Echo skipped"}, status_code=200)

                        from_number = msg.get("from")
                        text_body   = msg.get("text", {}).get("body")
                        attachments = msg.get("image") or msg.get("document") or []

                        audio, img_url, share_url, story_url, reply_id = await handler_whatsapp(
                            from_number, attachments, msg.get("reply_to", {})
                        )

                        background_tasks.add_task(
                            save_db,
                            wa_account_id, display_phone, data["object"],
                            from_number, customer_name
                        )

                        bot_h = await get_bot_handler(wa_account_id, data["object"], phone_id)
                        await bot_h.add_message(
                            from_number, text_body, audio, img_url,
                            share_url, story_url, reply_id
                        )

                    elif field == "statuses":
                        for status in value.get("statuses", []):
                            logging.info(
                                f"Message {status.get('id')} status: {status.get('status')} "
                                f"at {status.get('timestamp')}"
                            )
        except Exception as e:
            logging.error(f"Error processing webhook: {e}")
            return JSONResponse(content={"status": "error", "message": "Internal server error"}, status_code=500)

        return JSONResponse(content={"status": "success", "message": "Processed"}, status_code=200)