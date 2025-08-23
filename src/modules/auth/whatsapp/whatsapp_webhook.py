import os
import uuid
import json
import logging
import asyncio
from typing import Any, Dict, Optional
from fastapi import APIRouter, Request, BackgroundTasks, HTTPException
from fastapi.responses import JSONResponse

from src.database.db_connection import db_conn
from src.database.db_queries_history import db_history
from src.modules.bots.handler import handler_bot
from src.modules.bots.handler.handler_services import handler_services
from src.modules.bots.handler.handler_user_message import is_manual_response

logger = logging.getLogger(__name__)

# Для совместимости с waba обработчиками используем такой же сервис-имя
SERVICE_NAME = "whatsapp_node"


async def _find_whatsapp_record(business_id: str) -> Optional[Dict[str, Any]]:
    rows = await db_conn.execute_query("""
        SELECT business_id, whatsapp_phone, whatsapp_name, whatsapp_access_token, whatsapp_avatar_local
        FROM services.whatsapp
        WHERE business_id = $1
        LIMIT 1
    """, params=(business_id,), fetch=True)
    if not rows:
        return None
    return dict(rows[0])


async def process_node_event(business_id: str, payload: Dict[str, Any]):
    """
    payload expected from whatsapp.js:
    { id, from, phone, name, body, timestamp, isGroup, isFromMe }
    """
    try:
        rec = await _find_whatsapp_record(business_id)
        if not rec:
            logger.error("[process_node_event] no services.whatsapp record for business_id=%s", business_id)
            return

        phone_id = rec.get("whatsapp_phone")  # not identical to WABA phone_id, but keep to store
        access_token = rec.get("whatsapp_access_token")  # may be None

        msg_id = payload.get("id")
        sender_raw = payload.get("from")
        phone = payload.get("phone") or payload.get("from")
        name = payload.get("name") or ""
        body = payload.get("body") or ""
        ts_raw = payload.get("timestamp")
        is_group = bool(payload.get("isGroup"))
        is_from_me = bool(payload.get("isFromMe"))

        # Normalize timestamp to seconds if needed
        def _to_seconds(ts):
            try:
                t = float(ts)
            except Exception:
                return None
            if t > 1e11:
                return t / 1000.0
            return t
        ts_seconds = _to_seconds(ts_raw)

        # Build simple attachments list (node currently doesn't send media here)
        attachments_out = []

        customer_message = {
            "role": "customer",
            "content": body or "",
            "attachments": attachments_out
        }

        # Try to find thread_id in bots.bot_customers (by customer_id)
        rows_thread = await db_conn.execute_query('''
            SELECT thread_id, agent_id, agent_name
            FROM bots.bot_customers
            WHERE business_id = $1 AND customer_id = $2
            ORDER BY created_at DESC
            LIMIT 1
        ''', params=(business_id, phone), fetch=True)

        if rows_thread and rows_thread[0].get("thread_id"):
            thread_id = str(rows_thread[0]["thread_id"])
            agent_id = rows_thread[0].get("agent_id")
            agent_name = rows_thread[0].get("agent_name")
        else:
            thread_id = str(uuid.uuid4())
            agent_id = None
            agent_name = None

        # Save history and customer record
        await db_history(
            business_id = business_id,
            agent_id = agent_id,
            agent_name = agent_name or "",
            business_name = rec.get("whatsapp_name") or "",
            service = SERVICE_NAME,
            access_token = access_token,
            phone_id = phone_id,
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
            access_token = access_token,
            channel = "whatsapp",
            manager = None,
            thread_id = thread_id,
            customer_name = name,
            phone_number_id = phone_id,
        )

        if not bot_handler:
            logger.info("[process_node_event] No active agent for business=%s channel=whatsapp", business_id)
            return

        # Если включён ручной режим — не отправляем агенту
        try:
            if not await is_manual_response(agent_id, phone):
                await bot_handler.add_message(
                    user_id = phone,
                    user_text_message = body,
                    user_audio_transcription = None,
                    user_url_image = None,
                    user_url_share = None,
                    user_url_story = None,
                    user_url_files = None,
                    user_message_id = msg_id,
                    access_token = access_token
                )
        except Exception as e:
            logger.exception("[process_node_event] add_message failed for business=%s: %s", business_id, e)
    except Exception as e:
        logger.exception("[process_node_event] unexpected error: %s", e)


def whatsapp_node_webhook(private_router: APIRouter):
    @private_router.post("/whatsapp/business/node_webhook/{business_id}")
    async def handle_node_webhook(
        business_id: str,
        request: Request,
        background_tasks: BackgroundTasks
    ):
        """Endpoint for internal Node.js whatsapp server.
        Expects JSON body with message payload (see process_node_event docstring).
        Will enqueue processing in background and return 200 immediately.
        """
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON")

        # Basic validation
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Payload must be object")

        # Run processing in background
        background_tasks.add_task(process_node_event, business_id, payload)
        return JSONResponse({"status":"accepted"}, status_code=202)
