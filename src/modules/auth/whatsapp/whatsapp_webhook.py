import os
import time
import uuid
import json
import base64
import logging
import asyncio
from typing import Any, Dict, Optional
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Request, BackgroundTasks, HTTPException

from src.database.db_connection import db_conn
from src.modules.bots.handler import handler_bot
from src.database.db_queries_history import db_history
from src.modules.clients.chat.utils.chat_utils import SUBDIRS
from src.modules.bots.handler.handler_services import handler_services
from src.modules.bots.handler.handler_user_message import is_manual_response
from src.modules.bots.utils.process_user_image import save_base64_image, url_image
from src.modules.clients.chat.controllers.conn_manager import WSCONN_BUSINESS


def _to_seconds(ts):
    try:
        t = float(ts)
    except Exception:
        return None
    if t > 1e11:
        return t / 1000.0
    return t

async def process_node_event(business_id: str, payload: Dict[str, Any]):
    """payload expected from whatsapp.js:
    { id, from, phone, name, body, timestamp, isGroup, isFromMe }
    """
    try:   
        raw = payload.get('raw') or {}
        logging.info(f"Данные из WhatsApp: {json.dumps(raw, indent=4, ensure_ascii=False)}\n\n")
 
        sender = payload.get("from")
        msg_id = payload.get("id")
        if sender == 'status@broadcast' or sender.endswith('@broadcast') or ('status' in str(msg_id).lower()):
            return

        phone = payload.get("phone")
        name = payload.get("name") or ""
        text_body = payload.get("body") or ""
        is_group = bool(payload.get("isGroup"))
        is_from_me = bool(payload.get("isFromMe"))
        ts_raw = payload.get("timestamp")
        ts_seconds = _to_seconds(ts_raw)

        attachments_out = []
        media = payload.get("media") or {}
        if media:
            mimetype = media.get("mimetype") or ""
            filename = media.get("filename") or f"file-{int(time.time())}"
            orig_name = media.get("original_filename") or media.get("orig_name") or media.get("filename")

            # если media.data содержит data-uri префикс - чистим
            b64 = media.get("data")
            if b64 and isinstance(b64, str) and b64.startswith("data:"):
                try:
                    b64 = b64.split(',', 1)[1]
                except Exception:
                    b64 = media.get("data")

            # Только для небольших файлов - сохраняем через base64 pipeline
            try:
                if b64:
                    try:
                        if mimetype.startswith("image/"):
                            # старая логика для изображений
                            res = await save_base64_image(business_id, b64, filename, "user_image")
                            if res and res.get("public_url"):
                                display_name = orig_name or res.get("file_name")
                                attachments_out.append({
                                    "type": "image",
                                    "url": res["public_url"],
                                    "name": display_name,
                                    "stored_name": res.get("file_name"),
                                    "mimetype": mimetype
                                })
                        else:
                            # обрабатываем произвольный файл: сохраняем base64 как бинарник и формируем public_url
                            from src.modules.clients.chat.controllers.media_upload import save_base64_file
                            subfolder = SUBDIRS.get('file') or SUBDIRS.get('files') or 'files' 
                            res = await save_base64_file(business_id, b64, filename, mimetype, subfolder=subfolder)
                            if res and res.get("public_url"):
                                display_name = orig_name or filename
                                attachments_out.append({
                                    "type": "file",
                                    "url": res["public_url"],
                                    "name": display_name,
                                    "mimetype": mimetype
                                })
                    except Exception:
                        logging.exception("save_base64 failed for non-image")
            except Exception:
                logging.exception("save_base64_image failed")

            if media.get("url"):
                try:
                    public_url = await url_image(business_id, media.get("url"), None, None, access_token=None)
                    if public_url:
                        orig_name = media.get("original_filename") or media.get("orig_name") or media.get("filename")
                        display_name = orig_name or filename
                        attachments_out.append({
                            "type": "image" if mimetype.startswith("image") else "file",
                            "url": public_url,
                            "name": display_name,
                            "mimetype": mimetype
                        })
                except Exception:
                    logging.exception("url_image failed")

        attachments_input = []
        if attachments_out:
            for att in attachments_out:
                attachments_input.append({
                    "mime_type": att.get("mimetype") or "",
                    "url": att.get("url"),
                    "payload": {
                        "original_filename": att.get("name"),
                        "stored_name": att.get("stored_name") or att.get("name"),
                        "mimetype": att.get("mimetype")
                    }
                })

        # Извлекает данные бизнеса
        rows = await db_conn.execute_query("""
            SELECT business_id, business_name, agent_id, agent_name, 
                whatsapp_phone, whatsapp_name, whatsapp_access_token, whatsapp_avatar_local
            FROM services.whatsapp
            WHERE business_id = $1
            LIMIT 1
        """, params=(business_id,), fetch=True)
        if not rows:
            logging.error("[process_node_event] no services.whatsapp record for business_id=%s", business_id)
            return
        
        rec = rows[0]
        business_id = rec.get("business_id")
        business_name = rec.get("business_name")
        agent_id = rec.get("agent_id")
        agent_name = rec.get("agent_name")
        business_phone_id = rec.get("whatsapp_phone")
        business_access_token = rec.get("whatsapp_access_token")
        # business_access_token = "b8e604c3b4dfa41d4485c3ba16420694257bdc3bb05cb1d292eaf8bfd8c2cb30"
        
        outgoing = is_from_me
        try:
            bp = rec.get("whatsapp_phone")
            if bp:
                bp_at = f"{bp}@c.us"
                # если сообщение пришло от аккаунта бизнеса и есть поле to — это исходящее
                if payload.get("from") == bp_at and payload.get("to") and payload.get("to") != payload.get("from"):
                    outgoing = True
        except Exception:
            logging.exception("[process_node_event] outgoing detection failed")

        # Если сообщение отправлено самим подключённым аккаунтом (outgoing)
        if outgoing:
            try:
                recipient_raw = payload.get("to") or phone or (str(payload.get("from") or "").split("@")[0] if payload.get("from") else None)
                recipient = None
                if recipient_raw:
                    recipient = ''.join(ch for ch in str(recipient_raw) if ch.isdigit())

                logging.info(f"[process_node_event] outgoing detected from={payload.get('from')} to={payload.get('to')} isFromMe={is_from_me} recipient_raw={recipient_raw} recipient={recipient}")

                if not recipient:
                    logging.warning("[process_node_event] outgoing message but no recipient found")
                else:
                    try:
                        business_msg = {
                            "role": "business",
                            "content": text_body or "",
                            "attachments": attachments_out
                        }
                        
                        # сохраняем в историю
                        await db_conn.execute_query('''
                            INSERT INTO bots.bot_customer_messages (
                                business_id, business_name, customer_id, business_response
                            ) VALUES ($1, $2, $3, $4::jsonb)
                        ''', params=(business_id, business_name or rec.get("whatsapp_name") or "", recipient, json.dumps(business_msg)))
                    except Exception:
                        logging.exception("[process_node_event] failed to insert outgoing business message")

                    # Уведомляем UI агента по websocket, чтобы в чате отобразилось исходящее сообщение
                    try:
                        ws_msg = {
                            "type": "sent_message",
                            "customer_id": str(recipient),
                            "message": {
                                "text_response": text_body or "",
                                "attachments": attachments_out
                            }
                        }
                        await WSCONN_BUSINESS.send_personal_message(ws_msg, business_id)
                        logging.info(f"[process_node_event] ws notify sent for business={business_id} customer={recipient}")
                    except Exception:
                        logging.exception("[process_node_event] failed to notify ws about outgoing message")
            except Exception:
                logging.exception("[process_node_event] outgoing handling top-level error")
            
            return

        svc = {}
        try:
            svc = await handler_services(
                user_id = business_id, 
                user_attachment = attachments_input, 
                user_reply_to = payload.get("raw",{}).get("reply_to") or payload.get("reply_to"), 
                access_token = business_access_token
            )
        except Exception as e:
            logging.error(f"Handler error: {e}", exc_info=True)
            return
        
        customer_message = {
            "role": "customer",
            "content": text_body or "",
            "attachments": attachments_out
        }

        rows_thread = await db_conn.execute_query('''
            SELECT thread_id
            FROM bots.bot_customers
            WHERE business_id = $1 AND customer_id = $2
            ORDER BY 
                created_at DESC
            LIMIT 1
        ''', params=(business_id, phone), fetch=True)
        if rows_thread and rows_thread[0].get("thread_id"):
            thread_id = str(rows_thread[0]["thread_id"])
        else:
            thread_id = str(uuid.uuid4())

        # Сохраняем данные в БД
        await db_history(
            business_id = business_id,
            business_name = rec.get("whatsapp_name") or "",
            agent_id = agent_id,
            agent_name = agent_name or "",
            service = "whatsapp",
            access_token = business_access_token,
            phone_id = business_phone_id,
            thread_id = thread_id,
            customer_id = phone,
            customer_name = name,
            customer_message = customer_message,
            customer_avatar = rec.get("whatsapp_avatar_local") or ""
        )

        # Get bot handler for this business (channel = "whatsapp")
        bot_handler = await handler_bot.get_bot_handler(
            business_id = business_id,
            business_name = rec.get("whatsapp_name") or "",
            access_token = business_access_token,
            channel = "whatsapp",
            manager = None,
            thread_id = thread_id,
            customer_name = name,
            phone_number_id = business_phone_id,
        )
        if not bot_handler:
            logging.info("[process_node_event] No active agent for business=%s channel=whatsapp", business_id)
            return

        # Если включён ручной режим - не отправляем агенту
        try:
            if not await is_manual_response(agent_id, phone):
                await bot_handler.add_message(
                    user_id = phone,
                    thread_id = thread_id,
                    user_text_message = text_body,
                    user_audio_transcription = svc.get("audio_transcription"),
                    user_url_image = svc.get("image_url"),
                    user_url_share = svc.get("share_url"),
                    user_url_story = svc.get("story_url"),
                    user_url_files = svc.get("document_url") or svc.get("file_url"),
                    user_message_id = svc.get("reply_id"),
                    access_token = business_access_token
                )
        except Exception as e:
            logging.exception("[process_node_event] add_message failed for business=%s: %s", business_id, e)
    except Exception as e:
        logging.exception("[process_node_event] unexpected error: %s", e)


def whatsapp_webhook(private_router: APIRouter):
    @private_router.post("/wa/message/{user_id}")
    async def message(user_id: str, request: Request, background_tasks: BackgroundTasks):
        token = request.headers.get('x-internal-token')
        if token is None or token != os.getenv("INTERNAL_WA_SECRET"):
            raise HTTPException(status_code=401, detail="unauthorized")

        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"status":"error","message":"invalid json"}, status_code=400)

        background_tasks.add_task(process_node_event, user_id, payload)
        return {"status":"ok"}