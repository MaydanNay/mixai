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
from src.modules.bots.handler.handler_services import handler_services
from src.modules.bots.handler.handler_user_message import is_manual_response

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
        if media and media.get("data"):
            b64 = media.get("data")
            mimetype = (media.get("mimetype") or "")
            filename = media.get("filename") or f"file-{int(time.time())}"
            # декодируем
            try:
                binary = base64.b64decode(b64)
                save_dir = os.environ.get("WA_UPLOADS_DIR","/app/.uploads/business")
                os.makedirs(save_dir, exist_ok=True)
                save_path = os.path.join(save_dir, filename)
                with open(save_path, "wb") as f:
                    f.write(binary)
                public_base = os.environ.get("WA_PUBLIC_URL","https://mxr.kz")
                public_url = f"{public_base}/wa_uploads/{filename}"

                attachments_out.append({
                    "type": "file",
                    "url": public_url,
                    "name": filename,
                    "mimetype": mimetype
                })
            except Exception as e:
                logging.exception("failed decode/save media: %s", e)
            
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
            return JSONResponse(status_code=404, content={"status": "error", "message": "No token found"})
        
        rec = rows[0]
        business_id = rec.get("business_id")
        business_name = rec.get("business_name")
        agent_id = rec.get("agent_id")
        agent_name = rec.get("agent_name")
        business_phone_id = rec.get("whatsapp_phone")
        business_access_token = rec.get("whatsapp_access_token")
        business_access_token = "b8e604c3b4dfa41d4485c3ba16420694257bdc3bb05cb1d292eaf8bfd8c2cb30"
        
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
                    user_audio_transcription = None,
                    user_url_image = None,
                    user_url_share = None,
                    user_url_story = None,
                    user_url_files = None,
                    user_message_id = None,
                    access_token = business_access_token
                )
        except Exception as e:
            logging.exception("[process_node_event] add_message failed for business=%s: %s", business_id, e)
    except Exception as e:
        logging.exception("[process_node_event] unexpected error: %s", e)


def whatsapp_webhook(private_router: APIRouter):
    @private_router.post("/wa/message/{user_id}")
    async def message(user_id: str, request: Request, background_tasks: BackgroundTasks):
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"status":"error","message":"invalid json"}, status_code=400)

        background_tasks.add_task(process_node_event, user_id, payload)
        return {"status":"ok"}