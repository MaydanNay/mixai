import os
import json
import uuid
import httpx
import logging
import asyncio
from typing import Any
from cryptography.fernet import Fernet
from fastapi.responses import PlainTextResponse, JSONResponse
from fastapi import APIRouter, Query, Request, BackgroundTasks, Header, HTTPException

from src.database.db_connection import db_conn
from src.database.db_queries_history import db_history
from src.modules.bots.handler import handler_bot
from src.modules.auth.utils.verify_signature import verify_signature
from src.modules.bots.handler.handler_services import handler_services
from src.modules.bots.handler.handler_user_message import is_manual_response

# Глобальные переменные
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
META_APP_SECRET = os.getenv("META_APP_SECRET")
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
GRAPH_API_URL = "https://graph.facebook.com/v22.0"

# Настройка шифрования
key = os.getenv("ENCRYPTION_KEY")
if not key:
    raise ValueError("ENCRYPTION_KEY не задан")
cipher = Fernet(key)


async def process_whatsapp_event(data: dict[str, Any]):
    service = data.get("object")
    for entry in data.get("entry", []):
        errors = []
        for change in entry.get("changes", []):
            try:
                if change.get("field") != "messages":
                    continue

                wa_account_id = entry.get("id")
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

                # Извлекаем данные из БД
                rows = await db_conn.execute_query('''
                    SELECT business_id, business_name, agent_id, agent_name, waba_access_token
                    FROM services.waba
                    WHERE waba_phone_number_id = $1
                ''', params=(phone_id,))
                if not rows:
                    logging.error(f"[process] no record for phone_id={phone_id}")
                    return JSONResponse(status_code=404, content={"status": "error", "message": "No token found"})

                rec = rows[0]
                business_id = rec["business_id"]
                business_name = rec["business_name"]
                agent_id = rec["agent_id"]
                agent_name = rec["agent_name"]
                enc_token = rec["waba_access_token"]

                # Декодируем токен
                waba_token = cipher.decrypt(enc_token.encode()).decode()

                text_body = ""
                media_data = {}
                attachments_out: list[dict] = []

                # Проверка типа сообщения
                msg_type = msg.get("type")
                allowed_types = {"text", "image", "audio", "video", "document"}
                if msg_type not in allowed_types:
                    logging.info("[process_whatsapp_event] skipped message with unsupported type=%s (from=%s)", msg_type, from_number)
                    continue

                # Обработка текста
                if msg["type"] == "text":
                    text_body = msg.get("text", {}).get("body", "") or ""
                
                # # Обработка изображений
                # elif msg["type"] == "image":
                #     media_id = msg["image"]["id"]
                #     text_body = msg["image"].get("caption", "")
                #     async with httpx.AsyncClient() as client:
                #         response = await client.get(
                #             url = f"{GRAPH_API_URL}/{media_id}",
                #             headers={"Authorization": f"Bearer {waba_token}"}
                #         )
                #         media_data = response.json()

                # # Обработка аудиосообщений
                # elif msg["type"] == "audio":
                #     media_id = msg["audio"]["id"]
                #     async with httpx.AsyncClient() as client:
                #         response = await client.get(
                #             url = f"{GRAPH_API_URL}/{media_id}",
                #             headers = {"Authorization": f"Bearer {waba_token}"}
                #         )
                #         media_data = response.json()

                media_id = None
                doc_direct_url = None
                doc_name_meta = None
                media_data = {}

                # Обработка изображений / аудио / видео / документов
                if msg_type in {"image", "audio", "video", "document"}:
                    text_body = (msg.get(msg_type, {}).get("caption") or text_body) or ""

                    try:
                        media_id = msg.get(msg_type, {}).get("id")
                    except Exception:
                        media_id = None

                    if media_id:
                        async with httpx.AsyncClient() as client:
                            response = await client.get(
                                url = f"{GRAPH_API_URL}/{media_id}",
                                headers={"Authorization": f"Bearer {waba_token}"}
                            )
                            try:
                                media_data = response.json() or {}
                            except Exception:
                                media_data = {}

                    # Если документ - приготовим fallback URL (lookaside) и попробуем достать имя
                    if msg_type == "document":
                        doc_direct_url = media_data.get("url") or media_data.get("link") or f"https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid={media_id}"
                        doc_name_meta = media_data.get("file_name") or media_data.get("filename") or media_data.get("name") or None

                try:
                    result = await handler_services(from_number, [media_data], msg.get("reply_to", {}), waba_token)
                except Exception as e:
                    logging.error(f"Handler error: {e}")
                    continue
                
                audio_transcripts = result.get("audio_transcription")
                audio_urls = result.get("audio_url") or []
                image_urls = result.get("image_url") or []
                share_urls = result.get("share_url") or []
                story_urls = result.get("story_url") or []
                reply_id = result.get("reply_id") or None

                document_urls = result.get("document_url") or result.get("file_url") or result.get("doc_url") or []
                if not document_urls and doc_direct_url:
                    document_urls = [doc_direct_url]

                # small helper
                def _mime_to_ext(mime: str) -> str | None:
                    if not mime: 
                        return None
                    
                    mime = mime.split(";")[0].lower().strip()
                    mapping = {
                        "application/pdf": "pdf",
                        "application/msword": "doc",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
                        "application/vnd.ms-excel": "xls",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
                        "text/plain": "txt",
                    }
                    return mapping.get(mime)

                doc_name = None
                doc_name = (msg.get("document") or {}).get("filename") or (msg.get("document") or {}).get("file_name")
                if not doc_name:
                    doc_name = media_data.get("filename") or media_data.get("file_name") or media_data.get("name")
                if not doc_name:
                    mime = (media_data.get("mime_type") or (msg.get("document") or {}).get("mime_type") or "")
                    ext = _mime_to_ext(mime)
                    if ext and media_id:
                        doc_name = f"{media_id}.{ext}"
                    elif media_id:
                        doc_name = str(media_id)
                    else:
                        doc_name = None

                # Собираем attachments_out в едином формате {type, url}
                attachments_out = []
                for url in audio_urls:
                    if url:
                        attachments_out.append({"type": "audio", "url": url})
                for url in image_urls:
                    if url:
                        attachments_out.append({"type": "image", "url": url})
                for url in share_urls:
                    if url:
                        attachments_out.append({"type": "image", "url": url})
                for url in story_urls:
                    if url:
                        attachments_out.append({"type": "image", "url": url})
                for u in document_urls:
                    if not u: 
                        continue
                    name = doc_name_meta or doc_name
                    if not name:
                        try:
                            name = os.path.basename(u.split("?")[0])
                        except Exception:
                            name = None
                    attachments_out.append({"type": "document", "url": u, "name": name})

                # Содержимое: если есть транскрипт - используем
                content = text_body or ""
                if audio_urls and audio_transcripts:
                    content = audio_transcripts

                # Если нет ни контента, ни вложений - пропускаем сохранение/обработку
                if not content and not attachments_out:
                    logging.info("[process_whatsapp_event] empty content and no attachments - skipping record for from=%s, msg_type=%s", from_number, msg_type)
                    continue

                customer_message = {
                    "role": "customer",
                    "content": text_body or "",
                    "attachments": list(attachments_out)
                }

                if audio_urls and audio_transcripts:
                    customer_message["content"] = audio_transcripts
                #     for url in audio_urls:
                #         attachments_out.append({"type": "audio", "payload": {"url": url}})
                # if image_url:
                #     for url in image_url:
                #         attachments_out.append({"type": "image", "payload": { "url": url }})
                # if share_url:
                #     for url in share_url:
                #         attachments_out.append({"type": "image", "payload": { "url": url }})
                # if story_url:
                #     for url in story_url:
                #         attachments_out.append({"type": "image", "payload": { "url": url }})

                # Временная заглушка
                business_avatar_url = ""

                # Ищем уже существующий thread_id
                rows_thread = await db_conn.execute_query('''
                    SELECT thread_id
                    FROM bots.bot_customers
                    WHERE business_id = $1 AND customer_id = $2
                    ORDER BY 
                        created_at DESC
                    LIMIT 1
                ''', params=(business_id, from_number), fetch=True)
                if rows_thread and rows_thread[0].get("thread_id"):
                    thread_id = str(rows_thread[0]["thread_id"])
                else:
                    thread_id = str(uuid.uuid4())
                    
                # Сохраняем данные в БД
                # asyncio.create_task(db_history(
                await db_history(
                    business_id = business_id,
                    agent_id = agent_id,
                    agent_name = agent_name,
                    business_name = business_name,
                    # business_name = display_ph,
                    service = service,
                    access_token = enc_token,
                    phone_id = phone_id,
                    thread_id = thread_id,
                    customer_id = from_number,
                    customer_name = customer_name,
                    customer_message = customer_message,
                    customer_avatar = business_avatar_url
                )

                bot_handler = await handler_bot.get_bot_handler(
                    business_id = business_id,
                    business_name = business_name,
                    access_token = waba_token, 
                    channel = "waba",
                    manager = None,
                    thread_id = thread_id,
                    customer_name = None,
                    phone_number_id = phone_id,
                )
                if not bot_handler:
                    logging.info("No active agent for business=%s channel=%s - abort", business_id, service)
                    continue
            
                try:
                    # Если вкл ручной режим - не отправляем агенту
                    if not await is_manual_response(agent_id, from_number):
                        await bot_handler.add_message(
                            user_id = from_number, 
                            user_text_message = text_body, 
                            user_audio_transcription = audio_transcripts, 
                            user_url_image = image_urls, 
                            user_url_share = share_urls, 
                            user_url_story = story_urls,
                            user_url_files = None,
                            user_message_id = reply_id, 
                            access_token = waba_token
                        )
                except Exception as e:
                    logging.exception("Error while processing message with handler for agent=%s: %s", agent_id, e)
                    continue
            except Exception as e:
                logging.error(f"[process_whatsapp_event] unexpected error: {e}")
                errors.append(f"Error processing message: {e}")
        if errors:
            logging.error(f"Errors occurred: {errors}")


def webhook_whatsapp(private_router: APIRouter):
    @private_router.get("/whatsapp/business/webhook")
    async def verify_webhook(
        hub_mode: str  = Query(..., alias="hub.mode"),
        hub_challenge: str = Query(..., alias="hub.challenge"),
        hub_token: str = Query(..., alias="hub.verify_token")
    ):
        if hub_mode == "subscribe" and hub_token == VERIFY_TOKEN:
            return PlainTextResponse(hub_challenge, status_code=200)
        raise HTTPException(status_code=403, detail="Verification token mismatch")

    @private_router.post("/whatsapp/business/webhook")
    async def handle_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_hub_signature_256: str = Header(None, alias="X-Hub-Signature-256")
    ):
        # Проверка подписи
        raw_body = await request.body()
        if not verify_signature(raw_body, x_hub_signature_256, META_APP_SECRET):
            logging.warning("[handle_webhook] Invalid signature")
            raise HTTPException(status_code=403, detail="Invalid signature")

        # Разбор JSON
        data = json.loads(raw_body)
        if data.get("object") != "whatsapp_business_account" or not data.get("entry"):
            return JSONResponse(content={"status": "error", "message": "Bad payload structure"}, status_code=400)

        # logging.info(f"Данные из WABA: {json.dumps(data, indent=4, ensure_ascii=False)}\n\n")
        asyncio.create_task(process_whatsapp_event(data))

        return JSONResponse({"status":"success"}, status_code=200)