import os
import json
import logging
import uuid
from fastapi import HTTPException
from cryptography.fernet import Fernet
from datetime import datetime, timezone
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn
from src.modules.clients.chat.controllers.conn_manager import WSCONN_BUSINESS, WSCONN_AGENT
from src.modules.auth.waba.waba_send_message import send_whatsapp_message
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.chat.utils.chat_utils import _normalize_raw_message, normalize_attachments


# Теперь агрегируем последние сообщения по business_id
async def a(business_id, agent_id):
    """Возвращает список чатов (customers) для бизнеса + всегда добавляет только главный агент (is_main = TRUE).
    Если главный агент не найден, пытается использовать agent_id (из current_user) как запасной вариант.
    """
    # Получаем последние сообщения по bot_customers
    customers = await db_conn.execute_query('''
        SELECT bc.customer_id, bc.customer_name, bc.customer_avatar, bc.service, bc.last_read_at,
               lm.role, lm.message, lm.created_at
        FROM bots.bot_customers bc
            LEFT JOIN LATERAL (
                SELECT role, message, created_at
                FROM (
                    SELECT 'customer' as role, customer_message as message, created_at
                    FROM bots.bot_customer_messages bcm
                    WHERE bcm.customer_id = bc.customer_id 
                        AND bcm.business_id = bc.business_id 
                        AND bcm.customer_message IS NOT NULL
                        AND NULLIF(trim(bcm.customer_message::text), '') IS NOT NULL
                                            
                    UNION ALL
                                            
                    SELECT 'assistant' as role, assistant_response as message, created_at
                    FROM bots.bot_customer_messages bcm
                    WHERE bcm.customer_id = bc.customer_id 
                        AND bcm.business_id = bc.business_id 
                        AND bcm.assistant_response IS NOT NULL
                        AND NULLIF(trim(bcm.assistant_response::text), '') IS NOT NULL
                        AND NOT (bcm.assistant_response::text IN ('[]','{}','null','""'))
                    
                    UNION ALL
                                            
                    SELECT 'business' as role, business_response as message, created_at
                    FROM bots.bot_customer_messages bcm
                    WHERE bcm.customer_id = bc.customer_id 
                        AND bcm.business_id = bc.business_id 
                        AND bcm.business_response IS NOT NULL
                        AND NULLIF(trim(bcm.business_response::text), '') IS NOT NULL
                        AND NOT (bcm.business_response::text IN ('[]','{}','null','""'))
                ) all_messages
                ORDER BY 
                    created_at DESC
                LIMIT 1
            ) lm ON TRUE
        WHERE bc.business_id = $1::uuid
        ORDER BY 
            lm.created_at DESC
    ''', params=(business_id,), fetch=True)

    try:
        # Подтянем главного AI-агента бизнеса
        main_rows = await db_conn.execute_query("""
            SELECT agent_id, agent_name, agent_icon
            FROM bots.agent_configs
            WHERE business_id = $1 AND is_main = TRUE
            LIMIT 1
        """, params=(business_id,), fetch=True)
    except Exception:
        main_rows = None
        logging.exception("Failed to fetch agent_configs for business %s", business_id)
    
    main_agent = None
    if main_rows:
        main_agent = main_rows[0]
        main_agent_id = str(main_agent.get("agent_id"))
    else:
        main_agent_id = None

    # Если нет помеченного main, но в current_user передан agent_id — используем его как запасной вариант,
    # только если он действительно присутствует в agent_configs (для страховки).
    if not main_agent_id and agent_id:
        try:
            fallback = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_icon, is_main
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
                LIMIT 1
            """, params=(business_id, agent_id), fetch=True)
            if fallback:
                main_agent = fallback[0]
                main_agent_id = str(main_agent.get("agent_id"))
        except Exception:
            logging.exception("Failed to verify fallback agent_id %s for business %s", agent_id, business_id)

    # Мапа агентов - мы хотим работать только с главным агентом
    agents_map = {}
    if main_agent:
        agents_map[str(main_agent.get("agent_id"))] = {
            "agent_id": str(main_agent.get("agent_id")),
            "agent_name": main_agent.get("agent_name"),
            "agent_icon": main_agent.get("agent_icon")
        }

    ready = []
    existing_ids = set()
    for customer in (customers or []):
        customer_id = customer.get("customer_id")
        if customer_id is not None:
            customer_id = str(customer_id)

        existing_ids.add(customer_id)
    
        raw_msg = customer.get("message")

        # Попробуем нормализовать raw_msg в удобную структуру (dict с content/attachments/role)
        def _parse_raw_message(r):
            if r is None:
                return {"content": "", "attachments": [], "role": None}
            # already python objects
            if isinstance(r, dict):
                return r
            if isinstance(r, list):
                # поиск первого полезного dict-элемента
                for it in r:
                    if isinstance(it, dict):
                        return it
                # если нет dict - соберём строки
                joined = " ".join(str(it) for it in r if it)
                return {"content": joined, "attachments": []}
            # строка - попробуем распарсить JSON
            if isinstance(r, str):
                try:
                    parsed = json.loads(r)
                    return _parse_raw_message(parsed)
                except Exception:
                    return {"content": r, "attachments": []}
            return {"content": str(r), "attachments": []}

        msg = _parse_raw_message(raw_msg)

        # treat empty list/empty dict as no message
        def _is_empty_like(m):
            if m is None:
                return True
            if isinstance(m, list) and len(m) == 0:
                return True
            if isinstance(m, dict) and not any((k in m and m.get(k)) for k in ("content","text_response","message","attachments")):
                return True
            if isinstance(m, str) and not m.strip():
                return True
            return False

        if _is_empty_like(msg):
            # fallback: try to use raw string or mark as empty
            if isinstance(raw_msg, str) and raw_msg.strip():
                msg = {"content": raw_msg.strip(), "attachments": []}
            else:
                msg = {"content": "", "attachments": []}

        # Унифицированный доступ к тексту сообщения: ищем в нескольких ключах
        def _extract_text(m):
            if not isinstance(m, dict):
                return str(m or "")
            for k in ("content", "text_response", "message", "text"):
                v = m.get(k)
                if isinstance(v, str) and v.strip():
                    return v.strip()
                if isinstance(v, dict):
                    nested = _extract_text(v)
                    if nested:
                        return nested
            return ""
        
        # parsed = None
        # if raw_msg is None:
        #     parsed = None
        # elif isinstance(raw_msg, (dict, list)):
        #     parsed = raw_msg
        # else:
        #     try:
        #         parsed = json.loads(raw_msg)
        #     except Exception:
        #         parsed = raw_msg

        # if parsed is None:
        #     msg = {"content": ""}
        # elif isinstance(parsed, dict):
        #     msg = parsed
        # elif isinstance(parsed, list):
        #     first_dict = next((it for it in parsed if isinstance(it, dict)), None)
        #     if first_dict is not None:
        #         msg = first_dict
        #     else:
        #         msg = {"content": " ".join(str(it) for it in parsed if it is not None)}
        # else:
        #     msg = {"content": str(parsed)}

        # Текст и вложения
        text = _extract_text(msg) or ""
        raw_atts = msg.get("attachments", []) or []
        normalized_atts = normalize_attachments(raw_atts)

        # Базовое превью (файл / изображение / текст / нет сообщений)
        if normalized_atts:
            first_url = normalized_atts[0].get("url", "") if isinstance(normalized_atts[0], dict) else ""
            ext = first_url.rsplit(".", 1)[-1].lower() if "." in first_url else ""
            base_preview = "Изображение" if ext in ("jpg", "jpeg", "png", "gif") else "Файл"
        elif text.strip():
            base_preview = (text.strip()[:120]).replace("\n", " ")
        else:
            base_preview = "Нет сообщений"

        # Роль последнего сообщения (берём из lateral join)
        role = (customer.get("role") or "").lower()
        if not role:
            try:
                role_from_msg = (msg.get("role") or "").lower() if isinstance(msg, dict) else ""
                if role_from_msg:
                    role = role_from_msg
            except Exception:
                pass

        # Префиксы: Business -> "Вы:", Assistant -> "Агент:", Customer -> ничего
        if role == "business":
            preview = f"Вы: {base_preview}"
        elif role == "assistant":
            preview = f"Агент: {base_preview}"
        else:
            preview = base_preview

        last_time = customer.get("created_at")
        last_time_iso = last_time.isoformat() if last_time else ""

        # Флаг unread: если последняя роль - customer
        # и при этом last_read_at отсутствует или older, чем last_message.created_at
        last_read = customer.get("last_read_at")
        try:
            if customer.get("role") == "customer":
                if last_read:
                    unread_flag = bool(last_time and last_time > last_read)
                else:
                    unread_flag = True
            else:
                unread_flag = False
        except Exception:
            unread_flag = (customer.get("role") == "customer")

        customer_name = customer.get("customer_name")
        customer_avatar = customer.get("customer_avatar") or "/chat/images/defaultavatar.png"

        # Если этот customer_id равен главному агенту - подменим имя / аватар
        if customer_id and customer_id in agents_map:
            agent = agents_map[customer_id]
            customer_name = agent.get("agent_name") or customer_name
            if agent.get("agent_icon"):
                customer_avatar = agent.get("agent_icon")

        ready.append({
            "service": customer["service"],
            "customer_id": customer_id,
            "customer_name": customer_name,
            "customer_avatar": customer_avatar,
            "last_message": preview,
            "last_time": last_time_iso,
            "unread": unread_flag
        })

    # Добавляем главного агента в начало списка, только если он ещё не присутствует
    if main_agent:
        aid = str(main_agent.get("agent_id"))
        if aid not in existing_ids:
            buffer_msgs = WSCONN_AGENT.get_buffer(aid) if WSCONN_AGENT else []
            if buffer_msgs:
                last = buffer_msgs[-1]
                last_msg_text = (last.get("message", {}).get("text_response") or "")[:120]
                last_role = (last.get("role") or "").lower()
                if last_role == "business":
                    preview = f"Вы: {last_msg_text}"
                elif last_role == "assistant":
                    preview = f"Агент: {last_msg_text}"
                else:
                    preview = last_msg_text
                last_time = last.get("created_at") or ""
                unread = any(m.get("role") == "customer" for m in buffer_msgs)
            else:
                preview = "Нет сообщений"
                last_time = ""
                unread = False

            ready.insert(0, {
                "service": "agent",
                "customer_id": aid,
                "customer_name": main_agent.get("agent_name") or f"Агент {aid}",
                "customer_avatar": main_agent.get("agent_icon") or "/chat/images/defaultavatar.png",
                "last_message": preview,
                "last_time": last_time,
                "unread": unread
            })

    return ready


def chat(mixs_router: APIRouter, templates):
    @mixs_router.get("/business/api/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        is_owner = bool(current_user.get("mxr"))
        business_id = current_user.get("business_id")
        agent_id = current_user.get("agent_id")
        ready = await a(business_id, agent_id)

        return ready

    @mixs_router.get("/business/chats")
    async def chat_get(request: Request, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        role = current_user.get("role")
        is_owner = bool(current_user.get("mxr"))
        business_id = str(current_user.get("business_id"))
        agent_id = current_user.get("agent_id")

        ready = await a(business_id, agent_id)

        return templates.TemplateResponse("chats.html", {
            "request": request, 
            "role": role, 
            "chats": ready, 
            "is_owner": is_owner, 
            "business_id": business_id
        })

    @mixs_router.post("/api/set_manual_response")
    async def set_manual_response(
        request: Request,
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))

        data = await request.json()
        customer_id = data.get("customer_id")
        if not customer_id:
            return {"status": "error", "message": "Missing customer_id"}
        
        # Ручной режим
        manual_response = data.get("manual_response", True)
        expires_at = data.get("expires_at")
        if manual_response:
            if expires_at is not None:
                if not isinstance(expires_at, (int, float)):
                    raise HTTPException(status_code=400, detail="expires_at должен быть числом (Unix timestamp)")
                expires_at_dt = datetime.fromtimestamp(expires_at, timezone.utc).replace(tzinfo=None)
            else:
                expires_at_dt = None
        else:
            expires_at_dt = None

        # Определяем канал связи
        raw_channel = (data.get('channel') or '').strip().lower()
        if not raw_channel:
            try:
                fallback_row = await db_conn.execute_query("""
                    SELECT service
                    FROM bots.bot_customers
                    WHERE business_id = $1 AND customer_id = $2
                        LIMIT 1
                """, params=(business_id, customer_id), fetch=True)
                if fallback_row and fallback_row[0].get('service'):
                    raw_channel = str(fallback_row[0].get('service')).strip().lower()
                    logging.info("[set_manual_response] used fallback service from db: %s", raw_channel)
            except Exception:
                logging.exception("[set_manual_response] fallback service lookup failed")

        # Нормализация канала связи
        if 'instagram' in raw_channel:
            channel = 'instagram'
        elif 'telegram' in raw_channel:
            channel = 'telegram'
        elif 'waba' in raw_channel or 'whatsapp_business_account' in raw_channel: 
            channel = 'waba'
        elif 'whatsapp' in raw_channel:
            channel = 'whatsapp'
        else:
            channel = raw_channel
        
        logging.info("[set_manual_response] raw_channel = %s, normalized_channel = %s, business = %s, customer = %s, requested_manual = %s",
            raw_channel, channel, business_id, customer_id, manual_response)

        try:
            # Попытка найти агентов, которые заявили поддержку этого канала
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_active
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_channels @> $2::jsonb
                ORDER BY 
                    agent_active DESC NULLS LAST
                    LIMIT 1
            """, params = (business_id, json.dumps([channel])), fetch=True)
            if rows:
                agent_id = rows[0].get('agent_id')
                agent_active = bool(rows[0].get('agent_active', False))
            else:
                agent_id = None
                agent_active = False
        except Exception:
            logging.exception("Error while selecting agent for business=%s channel=%s", business_id, channel)
            return JSONResponse({"status": "error", "message": "agent lookup failed"}, status_code=500)

        # Нельзя выключить ручной режим без активного агента
        if manual_response is False:
            if not agent_id or not agent_active:
                return JSONResponse({
                    "status": "error",
                    "message": "Нет активных AI-агентов для этого канала.\nОтключить ручной режим невозможно."
                }, status_code=409)

        # Если агента нет - принудительно включаем ручной режим
        if not agent_active:
            manual_response = True

        try:
            await db_conn.execute_query('''
                INSERT INTO bots.bot_customers (
                    business_id, agent_id, customer_id, manual_response, manual_response_expires_at
                ) VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (business_id, customer_id)
                DO UPDATE 
                    SET agent_id = EXCLUDED.agent_id,
                        manual_response = EXCLUDED.manual_response, 
                        manual_response_expires_at = EXCLUDED.manual_response_expires_at,
                        updated_at = CURRENT_TIMESTAMP
            ''', params=(business_id, agent_id, customer_id, manual_response, expires_at_dt))
        except Exception:
            logging.exception("[set_manual_response] failed to upsert bot_customers")
            return JSONResponse({"status": "error", "message": "db error"}, status_code=500)
    
        return JSONResponse({"status": "ok", "expires_at": int(expires_at_dt.timestamp()) if expires_at_dt else None})
    

    @mixs_router.get("/business/{service}/{customer_id}/messages")
    async def get_history(
        request: Request,
        service: str, 
        customer_id: str, 
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
    
        history = []
        rows = await db_conn.execute_query('''
            SELECT agent_id, customer_id, customer_message, assistant_response, business_response, created_at
            FROM bots.bot_customer_messages
            WHERE business_id = $1 AND customer_id = $2
            ORDER BY 
                created_at ASC
        ''', params=(business_id, customer_id), fetch=True)
        if not rows:
            try:
                manual_row = await db_conn.execute_query('''
                    SELECT manual_response, manual_response_expires_at
                    FROM bots.bot_customers
                    WHERE business_id = $1 AND customer_id = $2
                ''', params=(business_id, customer_id), fetch=True)
            except Exception:
                logging.exception("[get_history] manual_response fallback query failed")
                return {"history": [], "manual_response": False, "expires_at": None}

            if manual_row:
                manual_response = manual_row[0]["manual_response"]
                expires_at = manual_row[0]["manual_response_expires_at"]
                if expires_at:
                    expires_at = int(expires_at.replace(tzinfo=timezone.utc).timestamp())
                else:
                    expires_at = None
                return {"history": [], "manual_response": bool(manual_response), "expires_at": expires_at}
            else:
                return {"history": [], "manual_response": False, "expires_at": None}

        # logging.info(f"[get_history] rows: {rows}")

        for row in rows:
            cm = row["customer_message"]
            ar = row["assistant_response"]
            br = row["business_response"]
            created_at = row["created_at"].isoformat()

            # Обработка customer_message
            if cm:
                cm_norm = _normalize_raw_message(cm)
                customer_atts = normalize_attachments(cm_norm.get("attachments") or [])
                customer_text = (cm_norm.get("content") or "").strip()
                if customer_text or (isinstance(customer_atts, list) and len(customer_atts) > 0):
                    history.append({
                        "role": "customer", 
                        "message": {
                            "text_response": customer_text,
                            "attachments": customer_atts
                        }, 
                        "created_at": created_at
                    })

            # Обработка ответа ассистента
            if ar:
                ar_norm = _normalize_raw_message(ar)
                assistant_atts = normalize_attachments(ar_norm.get("attachments") or [])
                assistant_text = (ar_norm.get("content") or "").strip()
                if assistant_text or (isinstance(assistant_atts, list) and len(assistant_atts) > 0):
                    history.append({
                        "role": "assistant", 
                        "message": {
                            "text_response": assistant_text,
                            "attachments": assistant_atts
                        }, 
                        "created_at": created_at
                    })
            
            # Обработка ответа бизнеса
            if br:
                br_norm = _normalize_raw_message(br)
                business_atts = normalize_attachments(br_norm.get("attachments") or [])
                business_text = (br_norm.get("content") or "").strip()
                if business_text or (isinstance(business_atts, list) and len(business_atts) > 0):
                    history.append({
                        "role": "business", 
                        "message": {
                            "text_response": business_text,
                            "attachments": business_atts
                        }, 
                        "created_at": created_at
                    })

        if (service or '').lower() == 'agent':
            logging.info("[get_history] service == 'agent' - forcing manual_response = False for agent chat")

            try:
                await db_conn.execute_query('''
                    INSERT INTO bots.bot_customers (
                        business_id, agent_id, service, customer_id,
                        manual_response, manual_response_expires_at, updated_at, created_at
                    ) VALUES ($1::uuid, $2::uuid, $3, $4, $5, $6, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    ON CONFLICT (business_id, customer_id)
                    DO UPDATE 
                        SET agent_id = EXCLUDED.agent_id,
                            service = EXCLUDED.service,
                            manual_response = EXCLUDED.manual_response,
                            manual_response_expires_at = EXCLUDED.manual_response_expires_at,
                            updated_at = CURRENT_TIMESTAMP
                ''', params=(business_id, customer_id, 'agent', customer_id, False, None))
            except Exception:
                logging.exception("[get_history] failed to upsert bot_customers for agent chat business=%s customer=%s", business_id, customer_id)

            return {"history": history, "manual_response": False, "expires_at": None}
        
        # Резолвим channel -> candidate(s) и ищем активного агента
        def channel_candidates(svc: str):
            s = (svc or "").lower()
            if "instagram" in s:
                return ["instagram"]
            if "whatsapp" in s or "waba" in s or "wa" in s:
                return ["whatsapp", "waba", "whatsapp_business_account"]
            if "telegram" in s:
                return ["telegram"]
            
            return [svc]
        
        agent_id = None
        agent_active = False
        found_channel = None
        for ch in channel_candidates(service):
            try:
                rows_agent = await db_conn.execute_query("""
                    SELECT agent_id, agent_active
                    FROM bots.agent_configs
                    WHERE business_id = $1 AND agent_channels @> $2::jsonb
                    ORDER BY 
                        agent_active DESC NULLS LAST
                    LIMIT 1
                """, params=(business_id, json.dumps([ch])), fetch=True)
            except Exception:
                logging.exception("Error while selecting agent for business=%s channel_candidate=%s", business_id, ch)
                rows_agent = None

            if rows_agent:
                agent_id = rows_agent[0].get("agent_id")
                agent_active = bool(rows_agent[0].get("agent_active", False))
                found_channel = ch
                break

        # Если нет активного агента, ставим manual_response = True
        manual_mode_flag = not agent_active
        service_to_save = found_channel or service or ''

        # Upsert записи в bots.bot_customers чтобы UI/другие endpoint-ы видели состояние
        try:
            await db_conn.execute_query('''
                INSERT INTO bots.bot_customers (
                    business_id, agent_id, service, customer_id,
                    manual_response, manual_response_expires_at, updated_at, created_at
                ) VALUES ($1::uuid, $2::uuid, $3, $4, $5, $6, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT (business_id, customer_id)
                DO UPDATE 
                    SET agent_id = EXCLUDED.agent_id,
                        service = EXCLUDED.service,
                        manual_response = COALESCE(bot_customers.manual_response, EXCLUDED.manual_response),
                        manual_response_expires_at = COALESCE(bot_customers.manual_response_expires_at, EXCLUDED.manual_response_expires_at),
                        updated_at = CURRENT_TIMESTAMP
            ''', params=(business_id, agent_id, service_to_save, customer_id, manual_mode_flag, None))
        except Exception:
            logging.exception("[get_history] failed to upsert bot_customers for business=%s customer=%s", business_id, customer_id)

        try:
            # Получаем manual_response и manual_response_expires_at
            manual_response_row = await db_conn.execute_query('''
                SELECT manual_response, manual_response_expires_at
                FROM bots.bot_customers
                WHERE business_id = $1 AND customer_id = $2
            ''', params=(business_id, customer_id), fetch=True)
        except Exception as e:
            logging.exception("[get_history] manual_response query failed")
            return {"history": history, "manual_response": False, "expires_at": None}
        
        manual_response = manual_response_row[0]["manual_response"] if manual_response_row else False
        expires_at = manual_response_row[0]["manual_response_expires_at"]
        if expires_at:
            expires_at = int(expires_at.replace(tzinfo=timezone.utc).timestamp())
        else:
            expires_at = None

        # logging.info(f"history: {history}\n\n\n")
        logging.info(f"manual_response: {manual_response}, expires_at: {expires_at}")
        
        return {"history": history, "manual_response": manual_response, "expires_at": expires_at}


    @mixs_router.post("/business/api/chats/{customer_id}/mark_read")
    async def mark_chat_read(request: Request, customer_id: str, current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))
        customer_id = str(customer_id)

        try:
            await db_conn.execute_query('''
                INSERT INTO bots.bot_customers (
                    business_id, customer_id, last_read_at, created_at, updated_at
                ) VALUES ($1::uuid, $2::text, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT (business_id, customer_id)
                DO UPDATE 
                    SET last_read_at = CURRENT_TIMESTAMP, 
                        updated_at = CURRENT_TIMESTAMP
            ''', params=(business_id, customer_id), fetch=False)
        except Exception:
            logging.exception("[mark_chat_read] failed to upsert last_read_at for business=%s customer=%s", business_id, customer_id)
            return JSONResponse({"status":"error", "message":"db error"}, status_code=500)

        return JSONResponse({"status":"ok"})


    @mixs_router.post("/business/api/chats/{customer_id}/clear")
    async def clear_chat_history(
        request: Request,
        customer_id: str, 
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))

        # Удаляем все сообщения этого чата
        await db_conn.execute_query('''
            DELETE FROM bots.bot_customer_messages
            WHERE business_id = $1 AND customer_id = $2
        ''', params=(business_id , customer_id))

        return {"status": "ok"}

    @mixs_router.delete("/business/api/chats/{customer_id}")
    async def delete_chat(
        request: Request,
        customer_id: str, 
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))

        # Удаляем историю диалога
        await db_conn.execute_query('''
            DELETE FROM bots.bot_customer_messages
            WHERE business_id  = $1 AND customer_id = $2
        ''', params=(business_id , customer_id))
        
        # Удаляем данные пользователя
        await db_conn.execute_query('''
            DELETE FROM bots.bot_customers
            WHERE business_id = $1 AND customer_id = $2
        ''', params=(business_id , customer_id))

        return {"status": "ok"}