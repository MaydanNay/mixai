import asyncio
import os
import json
import hmac
import hashlib
import logging
from typing import Any
from cryptography.fernet import InvalidToken, Fernet
from fastapi.responses import PlainTextResponse, JSONResponse
from fastapi import APIRouter, Query, Request, BackgroundTasks, Header, HTTPException

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.modules.bots.handler.handler_whatsapp import handler_whatsapp
from src.modules.clients.chat.controllers.conn_manager import manager_chat
from src.modules.bots.handler.handler_user_message import UserMessageHandler, process_callback

# Глобальные переменные
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
META_APP_SECRET = os.getenv("META_APP_SECRET")
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_ACCESS_TOKEN="EAAOID8ZBfnYUBOy1M1InidMFujrgZAjInXRHGpyngcm7DkQrqimOf2RL8RDm5WMo1CBGRUnMJ4qeN3rYsMXyJZA8VQkiXfJQBySsZAUIAnAVrMS1MNRAQUZCPVLl59XKyS6agRNm3nhoeWjTCO5ZAxHWZCbPUNwyVRDTxGMp4F69aaWgTSnMXRoVWuwrBoTSqj1"

# Настройка шифрования
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
cipher = Fernet(ENCRYPTION_KEY)

# Хранилище обработчиков
_bot_handlers = {}

def verify_signature(raw_body: bytes, sig_header: str) -> bool:
    """Проверяет HMAC-SHA256 подпись"""
    if not sig_header:
        return False
    received = sig_header.split("=", 1)[-1]
    expected = hmac.new(META_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(received, expected)


async def get_bot_handler(agent_id: str, channel: str, phone_number_id: str):
    if agent_id not in _bot_handlers:
        handler = UserMessageHandler(
            agent_id,
            process_callback=process_callback,
            access_token=WHATSAPP_ACCESS_TOKEN,
            channel=channel,
            phone_number_id=phone_number_id
        )
        await handler.start()
        _bot_handlers[agent_id] = handler
    return _bot_handlers[agent_id]

async def cleanup_bot_handlers():
    global _bot_handlers
    for agent_id in list(_bot_handlers.keys()):
        if not _bot_handlers[agent_id].is_active():
            del _bot_handlers[agent_id]

async def insert_bot_customers( 
    business_id: str, agent_id: str, service: str, access_token: str, 
    customer_id: str, customer_name: str, customer_message: str, customer_avatar: str) -> None:
    try:
        customer_message_json = json.dumps({"role": "user", "content": customer_message}, ensure_ascii=False)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                business_id, agent_id, service, access_token, customer_id, customer_name, customer_avatar, customer_message)
            VALUES 
                ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (agent_id, customer_id) DO NOTHING;
        ''', params=(business_id, agent_id, service, access_token, customer_id, customer_name, customer_avatar, customer_message_json))
    except Exception as e:
        logging.exception(f"[insert_bot_customers] {e}")

async def insert_bot_customer_messages(
    business_id: str, agent_id: str, service: str, customer_id: str, customer_message: Any) -> None:
    """Добавляет данные в таблицу bot_customer_messages"""
    try:
        customer_message_json: str = json.dumps({"role": "customer", "content": customer_message}, ensure_ascii=False)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customer_messages 
                (business_id, agent_id, service, customer_id, customer_message)
            VALUES 
                ($1, $2, $3, $4, $5::jsonb);
        ''', params=(business_id, agent_id, service, customer_id, customer_message_json))
    except Exception as e:
        logging.exception(f"[insert_bot_customer_messages] {e}")

async def get_bot_customer_messages(business_id: str, agent_id: str, customer_id: str) -> list[dict]:
    """Извлекает данные из таблицы bot_customer_messages"""
    try:
        rows = await db_conn.execute_query('''
            SELECT agent_id, customer_id, customer_message, assistant_response, created_at
            FROM bots.bot_customer_messages
            WHERE business_id = $1 AND agent_id = $2 AND customer_id = $3
        ''', params=(business_id, agent_id, customer_id,), fetch=True)
        return [dict(row) for row in rows] or []
    except Exception as e:
        logging.exception(f"[get_bot_customer_messages] {e}")
        return []



# async def save_db(agent_id, business_name, agent_service, customer_id, customer_name):
#     try:
#         await bot_db.insert_bots(agent_id, business_name, agent_service)
#         await bot_db.insert_bot_customers(agent_id, customer_id, customer_name)
#     except Exception as e:
#         logging.error(f"DB save error: {e}")

async def save_db(
    business_id: str, agent_id: str, business_name: str, service: str,
    access_token: str, customer_id: str, customer_name: str,
    customer_message: str, customer_avatar: str
):
    try:
        await bot_db.insert_bots(agent_id, business_name, service)
        await insert_bot_customers(
            business_id, agent_id, service, access_token, 
            customer_id, customer_name, customer_message, customer_avatar
        )
        await insert_bot_customer_messages(
            business_id, agent_id, service, customer_id, customer_message
        )
        
        msgs = await get_bot_customer_messages(business_id, agent_id, customer_id)
        if msgs:
            created_at = msgs[0]["created_at"].isoformat()
        
        # Формируем данные для отправки websocket
        message_data = {
            "type": "new_message",
            "business_id": business_id,
            "customer_id": customer_id,
            "message": {
                "role": "customer",
                "content": customer_message,
                "created_at": created_at
            }
        }
        await manager_chat.send_personal_message(json.dumps(message_data), agent_id)
    except Exception as bg_task_err:
        logging.error(f"[save_db] {bg_task_err}")


# async def update_webhook_whatsapp_id_by_business_name(whatsapp_id: str, business_name: str):
#     query = """
#         UPDATE services.whatsapp_business
#         SET webhook_whatsapp_id = $1, updated_at = CURRENT_TIMESTAMP
#         WHERE business_name = $2;
#     """
#     await db_conn.execute_query(query, (whatsapp_id, business_name))




# 0|mxr-api  | INFO - Данные для items_catalog получены
# 0|mxr-api  | INFO - {
# 0|mxr-api  |     "object": "whatsapp_business_account",
# 0|mxr-api  |     "entry": [
# 0|mxr-api  |         {
# 0|mxr-api  |             "id": "1408102027282144",
# 0|mxr-api  |             "changes": [
# 0|mxr-api  |                 {
# 0|mxr-api  |                     "value": {
# 0|mxr-api  |                         "messaging_product": "whatsapp",
# 0|mxr-api  |                         "metadata": {
# 0|mxr-api  |                             "display_phone_number": "77024383624",
# 0|mxr-api  |                             "phone_number_id": "678580845336324"
# 0|mxr-api  |                         },
# 0|mxr-api  |                         "contacts": [
# 0|mxr-api  |                             {
# 0|mxr-api  |                                 "profile": {
# 0|mxr-api  |                                     "name": "Diana"
# 0|mxr-api  |                                 },
# 0|mxr-api  |                                 "wa_id": "77470470059"
# 0|mxr-api  |                             }
# 0|mxr-api  |                         ],
# 0|mxr-api  |                         "messages": [
# 0|mxr-api  |                             {
# 0|mxr-api  |                                 "from": "77470470059",
# 0|mxr-api  |                                 "id": "wamid.HBgLNzc0NzA0NzAwNTkVAgASGBQzQTdDMjRFMTBGRDIzMDVEOEM2NAA=",
# 0|mxr-api  |                                 "timestamp": "1750358931",
# 0|mxr-api  |                                 "text": {
# 0|mxr-api  |                                     "body": "хай"
# 0|mxr-api  |                                 },
# 0|mxr-api  |                                 "type": "text"
# 0|mxr-api  |                             }
# 0|mxr-api  |                         ]
# 0|mxr-api  |                     },
# 0|mxr-api  |                     "field": "messages"
# 0|mxr-api  |                 }
# 0|mxr-api  |             ]
# 0|mxr-api  |         }
# 0|mxr-api  |     ]
# 0|mxr-api  | }
# 0|mxr-api  | INFO - Received webhook for wa_account_id=1408102027282144, field=messages

async def process_whatsapp_event(data: dict[str, Any]):
    try:
        for entry in data.get("entry", []):
            wa_account_id = entry.get("id")
            for change in entry.get("changes", []):
                if change.get("field") != "messages":
                    continue

                value = change.get("value", {})
                meta = value.get("metadata", {})
                phone_id = meta.get("phone_number_id")
                display_ph = meta.get("display_phone_number")

                contacts = value.get("contacts", [])
                msgs = value.get("messages", [])
                if not contacts or not msgs:
                    continue

                # Пропускаем эхо‑сообщения
                msg = msgs[0]
                if msg.get("is_echo"):
                    continue

                contact = contacts[0]
                customer_id = contact.get("wa_id")
                customer_name = contact.get("profile", {}).get("name", "")
                from_number = msg.get("from")
                text_body = msg.get("text", {}).get("body", "")
                attachments = msg.get("image") or msg.get("document") or []

                # Получаем токен из БД
                rows = await db_conn.execute_query('''
                    SELECT business_id, agent_id, waba_access_token
                    FROM services.whatsapp_business
                    WHERE waba_phone_number_id = $1
                ''', params=(phone_id,))
                if not rows:
                    logging.error(f"[process] no record for phone_id={phone_id}")
                    continue

                rec = rows[0]
                business_id = rec["business_id"]
                agent_id = rec["agent_id"]
                enc_token = rec["waba_access_token"]

                # Декодируем токен
                try:
                    token_bytes = (enc_token.encode() if isinstance(enc_token, str) else enc_token)
                    waba_token  = cipher.decrypt(token_bytes).decode()
                except InvalidToken as e:
                    logging.error(f"[process] invalid token for phone_id={phone_id}: {e}")
                    continue

                # Определяем канал связи 
                service = data.get("object")

                # Сохраняем в БД
                await save_db(
                    business_id, agent_id, display_ph,
                    service, enc_token,
                    from_number, customer_name, text_body, ""
                )

                # Вызываем хендлер и отправляем ответ
                try:
                    audio, img_url, share_url, story_url, reply_id = await handler_whatsapp(
                        from_number, attachments, msg.get("reply_to", {}))
                except Exception as e:
                    logging.error(f"[process] handler_whatsapp error: {e}")
                    continue

                try:
                    bot_h = await get_bot_handler(wa_account_id, data.get("object", ""), phone_id)
                    await bot_h.add_message(
                        from_number, text_body, audio, img_url,
                        share_url, story_url, reply_id
                    )
                except Exception as e:
                    logging.error(f"[process] add_message error: {e}")
    except Exception as e:
        logging.error(f"[process_whatsapp_event] unexpected error: {e}")

def webhook_whatsapp(private_router: APIRouter):
    @private_router.get("/whatsapp/business/webhook")
    async def verify_webhook(
        hub_mode: str  = Query(..., alias="hub.mode"),
        hub_challenge: str = Query(..., alias="hub.challenge"),
        hub_token: str = Query(..., alias="hub.verify_token")
    ):
        logging.info(f"[verify] mode={hub_mode}, token={hub_token}")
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
            logging.warning("[handle_webhook] Invalid signature")
            raise HTTPException(status_code=403, detail="Invalid signature")

        # Разбор JSON
        data = json.loads(raw_body)
        logging.info(f"Данные из WABA: {json.dumps(data, indent=4, ensure_ascii=False)}\n\n")

        # Валидация структуры
        if data.get("object") != "whatsapp_business_account" or not data.get("entry"):
            return JSONResponse(content={"status": "error", "message": "Bad payload structure"}, status_code=400)

        # Уносим всю логику в фон
        background_tasks.add_task(process_whatsapp_event, data)
        return JSONResponse({"status":"success"}, status_code=200)
        
        # # Обработка каждого entry
        # try:
        #     for entry in data["entry"]:
        #         wa_account_id = entry.get("id")
        #         for change in entry.get("changes", []):
        #             field = change.get("field")
        #             value = change.get("value", {})
        #             metadata = value.get("metadata", {})

        #             display_phone = metadata.get("display_phone_number")
        #             phone_id = metadata.get("phone_number_id")

        #             # Обработка входящих сообщений
        #             if field == "messages":
        #                 contacts = value.get("contacts", [])
        #                 msgs = value.get("messages", [])

        #                 contact = contacts[0]
        #                 customer_id = contact.get("wa_id")
        #                 customer_name = contact.get("profile", {}).get("name")

        #                 msg = msgs[0]
        #                 if msg.get("is_echo"):
        #                     # await update_webhook_whatsapp_id_by_business_name(wa_account_id, display_phone)
        #                     return JSONResponse(content={"status": "success", "message": "Echo skipped"}, status_code=200)

        #                 from_number = msg.get("from")
        #                 text_body = msg.get("text", {}).get("body")
        #                 attachments = msg.get("image") or msg.get("document") or []

        #                 # Извлекаем данные из БД
        #                 rows = await db_conn.execute_query("""
        #                     SELECT business_id, agent_id, waba_access_token 
        #                     FROM services.whatsapp_business 
        #                     WHERE waba_phone_number_id = $1
        #                 """, (phone_id,))
        #                 if not rows:
        #                     logging.error(f"No record for waba_phone_number_id={phone_id}")
        #                     return JSONResponse(status_code=404, content={"status":"error","message":"No token found"})

        #                 record = rows[0]
        #                 logging.info(f"Извлекли данные из БД\n\n{record}")

        #                 business_id = record["business_id"]
        #                 agent_id = record["agent_id"]
        #                 encrypted_token = record["waba_access_token"]

        #                 try:
        #                     waba_access_token = cipher.decrypt(encrypted_token).decode()
        #                 except Exception as e:
        #                     logging.error(f"Невалидный зашифрованный токен для phone_id={phone_id}: {e}")
        #                     return JSONResponse(status_code=500, content={"status":"error","message":"Invalid token"})


        #                 logging.info(f"Сохраняем данные в БД")

        #                 # background_tasks.add_task(
        #                 #     save_db,
        #                 #     wa_account_id, display_phone, data["object"],
        #                 #     from_number, customer_name)

        #                 # Сохраняем данные в БД
        #                 asyncio.create_task(save_db(
        #                     business_id, agent_id, display_phone,
        #                     service, encrypted_token, from_number, 
        #                     customer_name, text_body, ""
        #                 ))

        #                 logging.info(f"Данные в БД сохранены")

        #                 # # Проверка режима "ручного ответа"
        #                 # bot_handler = await get_bot_handler(agent_id, waba_access_token, "whatsapp_business_account")
        #                 # if await bot_handler.is_manual_response(from_number):
        #                 #     continue
                        
        #                 try:
        #                     audio, img_url, share_url, story_url, reply_id = await handler_whatsapp(
        #                         from_number, attachments, msg.get("reply_to", {}))
        #                 except Exception as e:
        #                     logging.error(f"Handler error: {e}")
        #                     return JSONResponse(status_code=500, content={"status": "error", "message": "Handler error"})
                
        #                 try:
        #                     bot_h = await get_bot_handler(wa_account_id, data["object"], phone_id)
        #                     await bot_h.add_message(
        #                         from_number, text_body, audio, img_url,
        #                         share_url, story_url, reply_id)
        #                 except Exception as add_msg_err:
        #                     logging.error(f"Ошибка при добавлении сообщения: {add_msg_err}")
        #                     return JSONResponse(status_code=500, content={"status": "error", "message": "Ошибка добавления сообщения"})
        #             elif field == "statuses":
        #                 for status in value.get("statuses", []):
        #                     logging.info(
        #                         f"Message {status.get('id')} status: {status.get('status')}"
        #                         f"at {status.get('timestamp')}")
        # except Exception as e:
        #     logging.error(f"Error processing webhook: {e}")
        #     return JSONResponse(content={"status": "error", "message": "Internal server error"}, status_code=500)

        # return JSONResponse(content={"status": "success", "message": "Processed"}, status_code=200)