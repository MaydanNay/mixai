# src/modules/clients/chat/controllers/ws_socket.py

import os
import uuid
import json
import asyncio
import logging
from cryptography.fernet import Fernet
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn
from src.modules.bots.handler import handler_bot
from src.modules.auth.whatsapp.whatsapp import send_whatsapp_message
from src.modules.auth.waba.waba_send_message import send_waba_message
from src.database.db_queries_history import insert_bot_customer_messages
from src.modules.auth.instagram.send_message_instagram import send_message_user
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.chat.utils.chat_utils import normalize_attachments, sanitize_payload_field
from src.modules.clients.chat.controllers.conn_manager import WSCONN_BUSINESS, WSCONN_AGENT, WSCONN_USER

# Настройка шифрования
key = os.getenv("ENCRYPTION_KEY")
if not key:
    raise ValueError("ENCRYPTION_KEY не задан")
cipher = Fernet(key)


async def insert_bot_customers(
    business_id: str, 
    business_name: str, 
    customer_id: str, 
    business_response: dict,
):
    try:
        await db_conn.execute_query('''
            INSERT INTO bots.bot_customers (
                business_id, business_name, customer_id, business_response
            ) VALUES ($1, $2, $3, $4::jsonb)
            ON CONFLICT (business_id, customer_id) 
            DO UPDATE 
                SET business_name = EXCLUDED.business_name,
                    business_response = EXCLUDED.business_response,
                    updated_at = CURRENT_TIMESTAMP
        ''', params=(business_id, business_name, customer_id, business_response))
    except Exception as e:
        logging.exception(f"[insert_bot_customers] {e}")

async def insert_contacts(user_id: str, contact_id: str, user_response: dict) -> None:
    try:
        await db_conn.execute_query('''
            INSERT INTO chats.contacts (
                user_id, contact_id, user_response
            ) VALUES ($1, $2, $3::jsonb)
            ON CONFLICT (user_id, contact_id) 
            DO UPDATE 
                SET user_response = EXCLUDED.user_response,
                updated_at = CURRENT_TIMESTAMP
        ''', params=(user_id, contact_id, user_response))
    except Exception as e:
        logging.exception(f"[insert_bot_customers] {e}")

async def lookup_thread(business_id, project_candidate, attempts=3, delay=0.12):
    """Попытка получить thread_id по project_id"""
    for i in range(attempts):
        rows_p = await db_conn.execute_query('''
            SELECT thread_id, agent_id
            FROM bots.projects
            WHERE business_id = $1 AND project_id = $2
            LIMIT 1
        ''', params=(business_id, str(project_candidate)), fetch=True)
        if rows_p:
            return rows_p[0].get('thread_id'), rows_p[0].get('agent_id')
        if i + 1 < attempts:
            await asyncio.sleep(delay)
    return None, None

async def _run_bot_handler_safe(bot_handler, **kwargs):
    try:
        await bot_handler.add_message(
            user_id = kwargs.get('project_id'),
            thread_id = kwargs.get('thread_id'),
            project_id = kwargs.get('project_id'),
            user_text_message = kwargs.get('user_msg'),
            user_audio_transcription = None,
            user_url_image = kwargs.get('image_urls') or None,
            user_url_share = None,
            user_url_story = None,
            user_url_files = kwargs.get('file_urls') or None,
            user_message_id = None,
            access_token = None
        )
    except asyncio.CancelledError:
        logging.info("Bot handler task cancelled for thread=%s", kwargs.get('thread_id'))
    except Exception:
        logging.exception("Background bot handler failed for thread=%s", kwargs.get('thread_id'))


def ws_socket(ws_router: APIRouter):
    @ws_router.websocket("/ws/agent")
    async def websocket_chat(websocket: WebSocket, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            await websocket.close(code=1008)
            return

        business_id = str(current_user.get("business_id"))
        business_name = current_user.get("business_name")
        if not business_id:
            await websocket.close(code=1008)
            return 

        agent_id = None
        agent_name = None
        access_token = "1"
        customer_name = "Maydan"
        thread_id = None
        # agent_id = "17841469658549096"
        # agent_name = "foryouflowers"
        
        try:
            qp = websocket.query_params
            agent_candidate = qp.get('agent_id')
            project_candidate = (qp.get('project_id') or None)
            test_flag = qp.get('test') in ('1', 'true', 'True') 
            
            # Проверяем, что агент принадлежит бизнесу
            if agent_candidate:
                rows = await db_conn.execute_query("""
                    SELECT agent_id, agent_name
                    FROM bots.agent_configs
                    WHERE business_id = $1 AND agent_id = $2
                """, params=(business_id, str(agent_candidate)))
                if rows:
                    agent_id = str(rows[0]["agent_id"])
                    agent_name = rows[0]["agent_name"]
                else:
                    logging.error("Попытка доступа к чужому agent_id = %s business = %s", agent_candidate, business_id)
                    await websocket.close(code=1008)
                    return
            else:
                await websocket.close(code=1008)
                return 
        except Exception:
            logging.exception("Ошибка при чтении agent_id из query params")

        if str(agent_candidate) != str(agent_id):
            logging.error("Mismatch: agent_candidate=%s != agent_id=%s", agent_candidate, agent_id)
            await websocket.close(code=1008)
            return

        # Ищем уже существующий thread_id
        if project_candidate and not test_flag:
            try:
                thread_lookup, maybe_agent = await lookup_thread(business_id, project_candidate)
                if thread_lookup:
                    thread_id = str(thread_lookup)
                if not agent_id and maybe_agent:
                    agent_id = str(maybe_agent)
            except Exception:
                logging.exception("Ошибка при lookup project thread_id")

        # Если нету thread_id - генерируем новый
        if not thread_id:
            thread_id = str(uuid.uuid4())
        if not agent_id:
            logging.error("[ws_socket] Агент не найден, закрываем WebSocket")
            await websocket.close(code=1008)
            return

        logging.info("WS connected: qp=%s selected project_candidate=%s initial thread_id=%s agent_id=%s",
            websocket.query_params, project_candidate, thread_id, agent_id
        )

        try:        
            # Регистрируем и запускаем websocket
            await WSCONN_AGENT.connect_agent(
                websocket = websocket, 
                agent_id = agent_id, 
                thread_id = thread_id, 
                project_id = project_candidate
            )
        except Exception:
            logging.exception("WSCONN_AGENT.connect_agent failed for agent=%s project=%s", agent_id, project_candidate)
            try:
                await websocket.close(code=1011, reason="connect_agent_failed")
            except Exception:
                pass
            return
        
        try:
            while True:
                try:
                    try:
                        data = await websocket.receive_json()
                    except WebSocketDisconnect as e:
                        close_code = getattr(e, "code", None)
                        client_host, client_port = websocket.scope.get("client", (None, None))
                        logging.info(
                            "WS disconnect (loop): agent_id=%s project=%s thread=%s client=%s:%s code=%s",
                            agent_id, project_candidate, thread_id, client_host, client_port, close_code
                        )
                        break
                    except Exception as e:
                        logging.exception("Ошибка чтения JSON в /ws/agent: %s (raw receive failed)", e)
                        try:
                            raw = await websocket.receive_text()
                            logging.warning("Received non-json text on ws: %s", raw[:1000])
                        except Exception:
                            pass
                        continue

                    if not isinstance(data, dict):
                        logging.warning("Received non-dict payload over ws: %s", type(data))
                        continue

                    # Отвечаем на ping
                    if data.get("type") == "ping":
                        try:
                            t0 = datetime.now(timezone.utc)
                            logging.debug("ping recv ts=%s agent=%s project=%s", t0.isoformat(), agent_id, project_candidate)
                            
                            await websocket.send_json({"type": "pong"})

                            t1 = datetime.now(timezone.utc)
                            elapsed_ms = int((t1 - t0).total_seconds() * 1000)
                            logging.debug("Sent pong to client for agent=%s project=%s ts=%s elapsed_ms=%s", agent_id, project_candidate, t1.isoformat(), elapsed_ms)
                        except Exception:
                            logging.exception("Failed to send pong")
                        continue

                    # Получаем и проверяем agent_id
                    incoming_agent_id = data.get("agent_id")
                    if incoming_agent_id is None:
                        incoming_agent_id = str(agent_id)
                    else:
                        incoming_agent_id = str(incoming_agent_id)   
                    if incoming_agent_id and incoming_agent_id != str(agent_id):
                        logging.warning("WS message rejected: incoming_agent_id = %s != agent_id = %s", incoming_agent_id, agent_id)
                        continue

                    # Получаем и проверяем project_id
                    incoming_project_id = data.get("project_id")
                    if incoming_project_id is None:
                        incoming_project_id = str(project_candidate)
                    else:
                        incoming_project_id = str(incoming_project_id)
                    if project_candidate and incoming_project_id and incoming_project_id != str(project_candidate):
                        logging.error("WS message rejected: incoming_project_id = %s != project_candidate = %s", incoming_project_id, project_candidate)
                        continue

                    # Если subscribe - обновляем клиента
                    if data.get("type") == "subscribe":
                        req_id = data.get("req_id")
                        new_proj = data.get("project_id") or None
                        new_thread = data.get("thread_id") or None
                        try:
                            await WSCONN_AGENT.update_subscription(
                                agent_id = agent_id, 
                                websocket = websocket, 
                                project_id = new_proj, 
                                thread_id = new_thread
                            )
                            await websocket.send_json({
                                "type": "subscribed",
                                "req_id": req_id,
                                "ok": True,
                                "project_id": new_proj,
                                "thread_id": new_thread
                            })
                        except Exception as ex:
                            logging.exception("Failed to update subscription")
                            try:
                                await websocket.send_json({
                                    "type": "subscribe_error",
                                    "req_id": req_id,
                                    "ok": False,
                                    "error": str(ex)
                                })
                            except Exception:
                                logging.warning("Failed to send subscribe_error")
                        continue
                except WebSocketDisconnect as e:
                    logging.info("WS disconnect: %s", e)
                    break
                except RuntimeError as e:
                    logging.error("WebSocket runtime error (probably not accepted or closed): %s", e)
                    break
                except Exception as e:
                    logging.exception("Ошибка чтения JSON в /ws/agent: %s", e)
                    continue

                # Поддерживаем разные формы
                raw_message = data.get("message") if isinstance(data.get("message"), (dict, str)) else None
                if raw_message is None:
                    raw_message = {
                        "text_response": data.get("text_response") or data.get("content") or "",
                        "attachments": data.get("attachments", [])
                    }

                # Нормализуем текст и вложения
                if isinstance(raw_message, dict):
                    user_msg = raw_message.get("text_response") or raw_message.get("content") or raw_message.get("text") or ""
                    attachments = raw_message.get("attachments") or []
                elif isinstance(raw_message, str):
                    user_msg = raw_message or ""
                    attachments = []
                if not user_msg and not attachments:
                    continue

                try:
                    # Нормализуем формат вложений к единому виду
                    attachments = normalize_attachments(attachments)
                except Exception:
                    logging.exception("normalize_attachments failed, falling back to raw attachments")
                    attachments = attachments if isinstance(attachments, list) else []

                try:
                    if not test_flag:
                        # логируем перед сохранением
                        logging.info("ws: saving user message: business_id = %s agent_id = %s project_id = %s thread_id = %s msg_preview = %s",
                            business_id, incoming_agent_id, incoming_project_id, thread_id, (user_msg or "")[:200]
                        )

                        # Сохраняем сообщение пользователя в БД
                        await insert_bot_customer_messages(
                            business_id = business_id,
                            business_name = business_name,
                            agent_id = incoming_agent_id,
                            agent_name = agent_name,
                            service = "ws",
                            thread_id = thread_id,
                            customer_id = incoming_project_id,
                            customer_message = {"role": "user", "content": user_msg, "attachments": attachments},
                            project_id = incoming_project_id
                        )

                        try:
                            if incoming_project_id:
                                await db_conn.execute_query("""
                                    UPDATE bots.projects 
                                        SET updated_at = now() 
                                    WHERE business_id = $1 AND project_id = $2
                                """, params=(business_id, incoming_project_id))
                        except Exception:
                            logging.exception("Failed to bump project.updated_at for project=%s", incoming_project_id)

                    else:
                        # Тестовый режим: пушим в in-memory буфер для этого agent-connection
                        WSCONN_AGENT.append_to_buffer(
                            agent_id = agent_id, 
                            role = "user", 
                            message = {"text_response": user_msg, "attachments": attachments},
                            created_at = datetime.now(timezone.utc).isoformat(),
                            thread_id = thread_id,
                            project_id = incoming_project_id
                        )
                except Exception:
                    logging.exception("Ошибка сохранения сообщения в историю")
                
                # сформировать idempotency_key
                idempotency_key = None
                msg_obj = data.get('message') or {}
                if isinstance(msg_obj, dict):
                    idempotency_key = msg_obj.get('idempotency_key') or None
                if not idempotency_key:
                    idempotency_key = data.get('idempotency_key') or uuid.uuid4().hex

                message_data = {
                    "type": "sent_message",
                    "customer_id": incoming_project_id or None,
                    "project_id": incoming_project_id,
                    "thread_id": thread_id,
                    "message": {
                        "text_response": user_msg,
                        "attachments": attachments
                    },
                    "idempotency_key": idempotency_key,
                    "created_at": datetime.now(timezone.utc).isoformat()
                }

                await WSCONN_AGENT.send_personal_message(
                    message = message_data, 
                    agent_id = agent_id, 
                    thread_id = thread_id,
                    project_id = incoming_project_id
                )

                # Подготавливаем списки URL изображений и файлов
                image_urls = [att.get("url") for att in attachments if isinstance(att, dict) and att.get("type") == "image"]
                file_urls = [att.get("url") for att in attachments if isinstance(att, dict) and att.get("type") != "image"]

                try:
                    # Отправляем сообщение в обработчик AI-агента
                    bot_handler = await handler_bot.get_bot_handler(
                        business_id = business_id,
                        business_name = business_name,
                        access_token = access_token, 
                        channel = "ws", 
                        manager = WSCONN_AGENT,
                        thread_id = thread_id,
                        customer_name = customer_name,
                        phone_number_id = None,
                        agent_id = incoming_agent_id,
                        agent_name = agent_name,
                        test_mode = test_flag,
                        project_id = incoming_project_id
                    )
                    if bot_handler is None:
                        logging.error("No bot_handler available for agent %s", incoming_agent_id)
                    else:
                        asyncio.create_task(_run_bot_handler_safe(
                            bot_handler,
                            business_id = business_id,
                            business_name = business_name,
                            access_token = access_token,
                            channel = "ws",
                            manager = WSCONN_AGENT,
                            thread_id = thread_id,
                            customer_name = customer_name,
                            phone_number_id = None,
                            agent_id = incoming_agent_id,
                            agent_name = agent_name,
                            test_mode = test_flag,
                            project_id = incoming_project_id,
                            user_msg = user_msg,
                            image_urls = image_urls,
                            file_urls = file_urls
                        ))
                except asyncio.TimeoutError:
                    try:
                        await websocket.send_json({"error": "Превышено время ожидания ответа"})
                    except Exception:
                        pass
                    break
                except Exception as e:
                    logging.error(f"Ошибка обработки сообщения: {e}", exc_info=True)
                    try:
                        await websocket.send_json({"error": "Внутренняя ошибка сервера"})
                    except Exception:
                        pass
        except Exception as e:
            logging.error(f"Unexpected error in websocket_chat: {e}", exc_info=True)
        finally:
            try:
                client_host, client_port = websocket.scope.get("client", (None, None))
                logging.info(
                    "WS closed (finally): agent_id=%s project=%s thread=%s client=%s:%s state=%s",
                    agent_id, project_candidate, thread_id, client_host, client_port, websocket.application_state
                )
                WSCONN_AGENT.disconnect_agent(websocket, agent_id)
            except Exception:
                logging.exception("Ошибка при отключении менеджера")
            try:
                s = getattr(websocket, 'scope', None)
                logging.debug("websocket.scope on finally: %s", s)
            except Exception:
                pass



















    @ws_router.websocket("/ws/business")
    async def websocket_endpoint(websocket: WebSocket, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            await websocket.close(code=1008)
            return
        
        customer_id = None
        business_id = current_user.get("business_id")
        business_name = current_user.get("business_name")
        await WSCONN_BUSINESS.connect(websocket, business_id)
        try:
            while True:
                try:
                    data = await websocket.receive_json()
                except WebSocketDisconnect as e:
                    logging.info("WS disconnect: %s", e)
                    break
                except RuntimeError as e:
                    logging.error("WebSocket runtime error (probably not accepted or closed): %s", e)
                    break
                except Exception as e:
                    logging.exception("Ошибка чтения JSON в /ws/business: %s", e)
                    continue

                # ping / pong поддержка
                if data.get("type") == "ping":
                    try:
                        await websocket.send_json({"type": "pong"})
                    except Exception:
                        pass
                    continue

                message = data.get("message", {})
                customer_id = data.get("customer_id")
                if not customer_id or not isinstance(message, dict):
                    await WSCONN_BUSINESS.send_personal_message({"error": "Invalid data"}, business_id)
                    continue

                idempotency_key = message.get("idempotencyKey") or message.get("clientMessageId") or uuid.uuid4().hex

                message_content = message.get("text_response", "")
                raw_atts = message.get("attachments", [])
                attachments = normalize_attachments(raw_atts)

                if not all(isinstance(att, dict) and "type" in att and "url" in att for att in attachments):
                    await WSCONN_BUSINESS.send_personal_message({"error": "Некорректный формат вложений"}, business_id)
                    continue

                business_response_obj = {
                    "role": "business",
                    "content": message_content,
                    "attachments": attachments
                }
                business_response = sanitize_payload_field(business_response_obj)

                # проверка по idempotency_key
                if idempotency_key:
                    exists = await db_conn.execute_query("""
                        SELECT 1 FROM bots.bot_customer_messages 
                        WHERE business_id = $1 
                            AND customer_id = $2 
                            AND idempotency_key = $3
                        LIMIT 1
                    """, params=(business_id, customer_id, idempotency_key), fetch=True)
                    if exists:
                        logging.info("[ws] duplicate suppressed by idempotency_key %s", idempotency_key)
                        continue

                # дополнительная защита: точный текст + недавний тайм-аут (например 8s)
                recent_same = await db_conn.execute_query("""
                    SELECT 1 FROM bots.bot_customer_messages 
                    WHERE business_id=$1 
                        AND customer_id=$2
                        AND business_response->>'content' = $3 
                        AND created_at > NOW() - INTERVAL '8 seconds' 
                    LIMIT 1
                """, params=(business_id, customer_id, message_content), fetch=True)
                if recent_same:
                    logging.info("[ws] duplicate suppressed by recent_same for %s -> %s", business_id, customer_id)
                    continue

                try:
                    # Сохраняем ответ бизнеса
                    await insert_bot_customers(business_id, business_name, customer_id, json.dumps(business_response))
                    await db_conn.execute_query('''
                        INSERT INTO bots.bot_customer_messages (
                            business_id, business_name, customer_id, business_response, idempotency_key
                        ) VALUES ($1, $2, $3, $4::jsonb, $5)
                    ''', params=(business_id, business_name, customer_id, json.dumps(business_response), idempotency_key))
                except Exception:
                    logging.exception("Ошибка записи business_response в БД")

                try:
                    rows = await db_conn.execute_query('''
                        SELECT customer_name, service, access_token, phone_id
                        FROM bots.bot_customers
                        WHERE business_id = $1 AND customer_id = $2
                    ''', params=(business_id, customer_id), fetch=True)
                    if not rows:
                        logging.error(f"Клиент с customer_id {customer_id} не найден")
                        continue

                    customer_name, service, encrypted_token, phone_number_id = rows[0]
                    access_token = ""
                    if encrypted_token:
                        try:
                            access_token = cipher.decrypt(encrypted_token.encode()).decode()
                        except Exception:
                            access_token = encrypted_token

                    # Отправляем внешним каналам (Instagram / WABA / WhatsApp)
                    if service == "instagram":
                        try:
                            business_image = [att["url"] for att in attachments if att.get("type") == "image"]
                            await send_message_user(
                                access_token = access_token, 
                                user_id = customer_id, 
                                assistant_text = message_content, 
                                assistant_images = business_image
                            )
                        except Exception as e:
                            await WSCONN_BUSINESS.send_personal_message({"error": str(e)}, business_id)
                            raise

                    elif service == "whatsapp_business_account":
                        if message_content and not attachments:
                            await send_waba_message(
                                access_token = access_token,
                                phone_number_id = phone_number_id,
                                recipient = customer_id,
                                text = message_content
                            )
                        for attachment in attachments:
                            url = attachment["url"]
                            file_ext = os.path.splitext(url)[1].lower()
                            filename = os.path.basename(url)
                            if file_ext in ['.jpg', '.jpeg', '.png']:
                                await send_waba_message(
                                    access_token = access_token,
                                    phone_number_id = phone_number_id,
                                    recipient = customer_id,
                                    image_url = url,
                                    caption = message_content if message_content else None
                                )
                            elif file_ext in ['.mp4', '.3gp']:
                                await send_waba_message(
                                    access_token = access_token,
                                    phone_number_id = phone_number_id,
                                    recipient = customer_id,
                                    video_url = url,
                                    caption = message_content if message_content else None
                                )
                            elif file_ext in ['.mp3', '.ogg', '.aac', '.m4a', '.amr', '.opus']:
                                await send_waba_message(
                                    access_token = access_token,
                                    phone_number_id = phone_number_id,
                                    recipient = customer_id,
                                    audio_url = url
                                )
                            elif file_ext in ['.pdf', '.doc', '.docx', '.txt', '.xlsx', '.xls', '.ppt', '.pptx']:
                                await send_waba_message(
                                    access_token = access_token,
                                    phone_number_id = phone_number_id,
                                    recipient = customer_id,
                                    document_url = url,
                                    filename = filename
                                )
                            else:
                                logging.warning(f"Неподдерживаемый тип файла: {file_ext}")

                    elif service == "whatsapp":
                        if message_content and not attachments:
                            await send_whatsapp_message(
                                user_id = str(business_id),
                                number = customer_id,
                                message = message_content,
                                idempotency_key = idempotency_key
                            )
                        else:
                            sent_caption = False
                            for attachment in attachments:
                                url = attachment.get("url")
                                typ = attachment.get("type")
                                filename = attachment.get("name")
                                if not url:
                                    logging.warning("attachment without url, skip")
                                    valid_attachments = [a for a in attachments if isinstance(a, dict) and a.get("url")]
                                    if not valid_attachments and not message_content:
                                        await WSCONN_BUSINESS.send_personal_message({"error":"Нет валидных вложений/сообщения"}, business_id)
                                        continue
                                    
                                caption = message_content if (message_content and not sent_caption) else None
                                try:
                                    await send_whatsapp_message(
                                        user_id = str(business_id),
                                        number = customer_id,
                                        message = caption,
                                        image_url = url,
                                        media_type = typ,
                                        filename = filename
                                    )
                                    if caption:
                                        sent_caption = True
                                except Exception:
                                    logging.exception(f"Failed sending attachment {url} to {customer_id}")
                except Exception:
                    logging.exception("Ошибка отправки в внешний канал")
                
                # Уведомляем UI (агента) что сообщение отправлено
                message_data = {
                    "type": "sent_message",
                    "customer_id": str(customer_id),
                    "message": {
                        "text_response": message_content,
                        "attachments": attachments
                    },
                    "idempotency_key": idempotency_key
                }
                try:
                    await WSCONN_BUSINESS.send_personal_message(message_data, business_id)
                except Exception:
                    logging.exception("Ошибка при отправке подтверждения агенту")
        except WebSocketDisconnect as e:
            logging.info(f"WebSocketDisconnect: {e}")
        finally:
            WSCONN_BUSINESS.disconnect(websocket, business_id)



    @ws_router.websocket("/ws/user")
    async def websocket_endpoint(websocket: WebSocket, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            await websocket.close(code=1008)
            return
        
        contact_id = None
        user_id = current_user.get("user_id")
        if not user_id:
            await websocket.close(code=1008)
            return 
        
        # Регистрируем и запускаем websocket
        await WSCONN_USER.connect(websocket, user_id)
        try:
            while True:
                try:
                    data = await websocket.receive_json()
                except WebSocketDisconnect as e:
                    logging.info("WS disconnect: %s", e)
                    break
                except RuntimeError as e:
                    logging.error("WebSocket runtime error (probably not accepted or closed): %s", e)
                    break
                except Exception as e:
                    logging.exception("Ошибка чтения JSON в /ws/user: %s", e)
                    continue

                message = data.get("message", {})
                contact_id = data.get("contact_id")
                if not contact_id or not isinstance(message, dict):
                    await WSCONN_USER.send_personal_message({"error": "Invalid data"}, user_id)
                    continue

                message_content = message.get("text_response", "")
                raw_atts = message.get("attachments", [])

                attachments = normalize_attachments(raw_atts)
                if not all(isinstance(att, dict) and "type" in att and "url" in att for att in attachments):
                    await WSCONN_USER.send_personal_message({"error": "Некорректный формат вложений"}, user_id)
                    continue

                user_response = {
                    "role": "user",
                    "content": message_content,
                    "attachments": attachments
                }
                user_response_json = json.dumps(user_response, ensure_ascii=False)
                    
                await insert_contacts(user_id, contact_id, user_response_json)
                await db_conn.execute_query('''
                    INSERT INTO chats.contact_messages (
                        user_id, contact_id, user_response
                    ) VALUES ($1, $2, $3::jsonb)
                ''', params=(user_id, contact_id, user_response_json))
                
                rows = await db_conn.execute_query('''
                    SELECT contact_name, service, access_token, phone_id
                    FROM chats.contacts
                    WHERE user_id = $1 AND contact_id = $2
                ''', params=(user_id, contact_id), fetch=True)
                if not rows:
                    logging.error(f"Собеседник с contact_id {contact_id} не найден")
                    continue

                contact_name, service, encrypted_token, phone_number_id = rows[0]
                access_token = cipher.decrypt(encrypted_token.encode()).decode()
            
                message_data = {
                    "type": "sent_message",
                    "contact_id": contact_id,
                    "message": {
                        "text_response": message_content,
                        "attachments": attachments
                    }
                }
                await WSCONN_USER.send_personal_message(message_data, user_id)
        except WebSocketDisconnect as e:
            logging.info(f"WebSocketDisconnect: {e}")
        finally:
            WSCONN_USER.disconnect(websocket, user_id)