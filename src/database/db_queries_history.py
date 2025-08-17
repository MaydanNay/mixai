import json
import logging
from uuid import UUID
from typing import Optional
from datetime import datetime, timezone

from src.database.db_connection import db_conn
from src.database.db_queries_bot import bot_db
from src.modules.clients.chat.controllers.conn_manager import manager_chat


def _normalize_to_role_content(obj):
    """Возвращает dict {'role':..., 'content':...} из разных входных форм."""
    # None => пустой ассистент
    if obj is None:
        return {"role": "assistant", "content": ""}

    # если это строка - попробуем распарсить JSON, иначе возьмём как текст
    if isinstance(obj, str):
        try:
            parsed = json.loads(obj)
        except Exception:
            return {"role": "assistant", "content": obj}

        obj = parsed  # продолжим обработку ниже

    # если bytes - декодируем и рекурсивно
    if isinstance(obj, (bytes, bytearray)):
        try:
            return _normalize_to_role_content(obj.decode("utf-8"))
        except Exception:
            return {"role": "assistant", "content": str(obj)}

    # если dict - ожидаемые поля
    if isinstance(obj, dict):
        role = obj.get("role") or obj.get("actor") or obj.get("sender") or "assistant"
        # content может быть в разных ключах
        content = obj.get("content") or obj.get("message") or obj.get("text") or ""
        return {"role": role, "content": content}

    # если list/tuple - ищем первый dict внутри, либо интерпретируем как [role, content]
    if isinstance(obj, (list, tuple)):
        for item in obj:
            if isinstance(item, dict):
                return _normalize_to_role_content(item)
        if len(obj) >= 2 and isinstance(obj[0], str):
            return {"role": obj[0], "content": str(obj[1])}
        # fallback - склеим элементы
        return {"role": "assistant", "content": " ".join(map(str, obj))}

    # для любых прочих типов
    return {"role": "assistant", "content": str(obj)}



async def insert_bot_customers(
    business_id: str | UUID,
    business_name: str,
    agent_id: str | UUID, 
    agent_name: str,
    service: str,
    access_token: str, 
    phone_id: str,
    thread_id: str | UUID, 
    customer_id: str, 
    customer_name: str, 
    customer_message: dict, 
    customer_avatar: str
):
    try:
        customer_message_json = json.dumps(customer_message, ensure_ascii=False)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers(
                business_id, business_name, agent_id, agent_name, service, access_token, phone_id, thread_id, customer_id, customer_name, customer_avatar, customer_message
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            ON CONFLICT (business_id, thread_id)
            DO UPDATE 
                SET agent_name = EXCLUDED.agent_name,
                    customer_name = EXCLUDED.customer_name,
                    customer_avatar = EXCLUDED.customer_avatar,
                    customer_message = EXCLUDED.customer_message,
                    updated_at = CURRENT_TIMESTAMP
        ''', params=(business_id, business_name, agent_id, agent_name, service, access_token, phone_id, thread_id, customer_id, customer_name, customer_avatar, customer_message_json))
    except (TypeError, ValueError) as e:
        logging.error(f"[insert_bot_customers] Ошибка сериализации JSON: {e}")

async def insert_bot_customer_messages(
    business_id: str | UUID,
    business_name: str,
    agent_id: str | UUID, 
    agent_name: str, 
    service: str, 
    thread_id: str | UUID, 
    customer_id: str, 
    customer_message: dict
):
    try:
        customer_message_json = json.dumps(customer_message, ensure_ascii=False)
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customer_messages (
                business_id, business_name, agent_id, agent_name, service, thread_id, customer_id, customer_message
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8);
        ''', params=(business_id, business_name, agent_id, agent_name, service, thread_id, customer_id, customer_message_json))
    except (TypeError, ValueError) as e:
        logging.error(f"[insert_bot_customer_messages] Ошибка сериализации JSON: {e}")


async def get_bot_customer_messages(
    business_id: str | UUID, 
    agent_id: str | UUID, 
    thread_id: str | UUID,
    customer_id: str = None
) -> list[dict]:
    """Извлекает данные из таблицы bot_customer_messages"""
    try:
        rows = await db_conn.execute_query('''
            SELECT customer_id, customer_message, assistant_response, business_response, created_at
            FROM bots.bot_customer_messages
            WHERE business_id = $1 AND agent_id = $2 AND thread_id = $3
        ''', params=(business_id, agent_id, thread_id,), fetch=True)

        out = []
        for row in rows:
            r = dict(row)
            for field in ("customer_message", "assistant_response", "business_response"):
                raw = r.get(field)
                try:
                    norm = _normalize_to_role_content(raw)
                    r[field] = json.dumps(norm, ensure_ascii=False)
                except Exception as e:
                    logging.exception("[get_bot_customer_messages] normalize error for %s: %s", field, e)
                    r[field] = json.dumps({"role": "assistant", "content": ""}, ensure_ascii=False)
            out.append(r)

        return out or []
    except Exception as e:
        logging.error(f"[get_bot_customer_messages] Ошибка при чтении из БД: {e}")
        return []



async def db_history(
    business_id: str | UUID, 
    agent_id: str | UUID,
    agent_name: str,
    business_name: str = None,
    service: str = None,
    access_token: str = None, 
    phone_id: str = None,
    thread_id: str | UUID = None,
    customer_id: str = None,
    customer_name: str = None,
    customer_message: Optional[dict] = None, 
    customer_avatar: Optional[str]  = None
):
    if customer_message is None:
        customer_message = {}

    try:
        # await bot_db.insert_bots(business_id, agent_id, agent_name, service)
        await insert_bot_customers(
            business_id, business_name, agent_id, agent_name, service, access_token, 
            phone_id, thread_id, customer_id, customer_name, customer_message, customer_avatar
        )
        await insert_bot_customer_messages(
            business_id, business_name, agent_id, agent_name, 
            service, thread_id, customer_id, customer_message
        )
        
        # Обновляем последнее сообщение в bots.bot_customers
        # customer_message_json = json.dumps(customer_message, ensure_ascii=False)
        # await db_conn.execute_query('''
        #     UPDATE bots.bot_customers
        #     SET customer_message = $1,
        #         updated_at = CURRENT_TIMESTAMP
        #     WHERE agent_id = $2 AND customer_id = $3
        # ''', params=(customer_message_json, agent_id, customer_id))

        msgs = await get_bot_customer_messages(business_id, agent_id, thread_id)
        if msgs:
            created_at = msgs[-1]["created_at"].isoformat()
        created_at = datetime.now(timezone.utc).isoformat()

        ws_attachments = [
            {"type": att["type"], "url": att["payload"]["url"]}
            for att in customer_message.get("attachments", [])
            if att["type"] in ["audio", "image", "video", "share", "story"]
        ]

        # Формируем данные для отправки websocket
        message_data = {
            "type": "new_message",
            "service": service,
            "business_id": business_id,
            "customer_id": customer_id,
            "customer_name": customer_name,
            "message": {
                "role": "customer",
                "text_response": customer_message["content"],
                "attachments": ws_attachments,
                "created_at": created_at
            }
        }
        logging.info(f"[new_message] business_id = {business_id}")
        try:
            await manager_chat.send_personal_message(message_data, business_id)
        except Exception:
            logging.exception("Ошибка при отправке подтверждения агенту")
    except Exception as bg_task_err:
        logging.error(f"[db_history] {bg_task_err}")


async def delete_bot_customer_history(
    business_id: str | UUID, 
    agent_id: str | UUID, 
    thread_id: str | UUID
):
    """Удаляет все записи о диалоге с данным пользователем:
        - из bots.bot_customer_messages
        - из bots.bot_customers
    """
    try:
        # Удаляем из истории сообщений
        await db_conn.execute_query('''
            DELETE FROM bots.bot_customer_messages
            WHERE business_id = $1 AND agent_id = $2 AND thread_id = $3
        ''', params=(business_id, agent_id, thread_id))

        # Удаляем запись о самом пользователе
        await db_conn.execute_query('''
            DELETE FROM bots.bot_customers
            WHERE business_id = $1 AND agent_id = $2 AND thread_id = $3
        ''', params=(business_id, agent_id, thread_id))
        logging.info(f"История диалога удалена для business_id={business_id}, agent_id={agent_id}, thread_id={thread_id}")
    except Exception as e:
        logging.error(f"[delete_bot_customer_history] Ошибка при удалении истории: {e}")
        raise
