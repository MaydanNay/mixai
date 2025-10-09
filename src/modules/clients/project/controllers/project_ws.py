# src/modules/clients/project/controllers/project_ws.py

import uuid
import asyncio
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from src.database.db_connection import db_conn
from src.modules.bots.handler import handler_bot
from src.database.db_project_history import insert_bot_user_messages
from src.modules.clients.chat.controllers.conn_manager import WSCONN_AGENT
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.chat.utils.chat_utils import normalize_attachments, sanitize_payload_field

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


def project_ws(project_router: APIRouter):
    @project_router.websocket("/ws/agent")
    async def project_websocket(websocket: WebSocket, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            await websocket.close(code=1008)
            return

        thread_id = None
        agent_id = None
        agent_name = None
        access_token = "1"
        customer_name = "Maydan"
        
        business_id = str(current_user.get("business_id"))
        business_name = current_user.get("business_name")
        if not business_id:
            await websocket.close(code=1008)
            return 
        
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
                    logging.error("[project_ws] Попытка доступа к чужому agent_id = %s business = %s", agent_candidate, business_id)
                    await websocket.close(code=1008)
                    return
            else:
                await websocket.close(code=1008)
                return 
        except Exception:
            logging.exception("[project_ws] Ошибка при чтении agent_id из query params")

        if str(agent_candidate) != str(agent_id):
            logging.error("[project_ws] Mismatch: agent_candidate=%s != agent_id=%s", agent_candidate, agent_id)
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
                logging.exception("[project_ws] Ошибка при lookup project thread_id")

        # Если нету thread_id - генерируем новый
        if not thread_id:
            thread_id = str(uuid.uuid4())
        if not agent_id:
            logging.error("[project_ws] Агент не найден, закрываем WebSocket")
            await websocket.close(code=1008)
            return

        logging.info(
            "[project_ws] WS connected: qp=%s selected project_candidate=%s initial thread_id=%s agent_id=%s",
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
            logging.exception("[project_ws] WSCONN_AGENT.connect_agent failed for agent=%s project=%s", agent_id, project_candidate)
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
                            "[project_ws] WS disconnect (loop): agent_id=%s project=%s thread=%s client=%s:%s code=%s",
                            agent_id, project_candidate, thread_id, client_host, client_port, close_code
                        )
                        break
                    except Exception as e:
                        logging.exception("[project_ws] Ошибка чтения JSON в /ws/agent: %s (raw receive failed)", e)
                        try:
                            raw = await websocket.receive_text()
                            logging.warning("[project_ws] Received non-json text on ws: %s", raw[:1000])
                        except Exception:
                            pass
                        continue

                    if not isinstance(data, dict):
                        logging.warning("[project_ws] Received non-dict payload over ws: %s", type(data))
                        continue

                    # Отвечаем на ping
                    if data.get("type") == "ping":
                        try:
                            t0 = datetime.now(timezone.utc)
                            logging.debug("[project_ws] ping recv ts=%s agent=%s project=%s", t0.isoformat(), agent_id, project_candidate)
                            
                            await websocket.send_json({"type": "pong"})

                            t1 = datetime.now(timezone.utc)
                            elapsed_ms = int((t1 - t0).total_seconds() * 1000)
                            logging.debug("[project_ws] Sent pong to client for agent=%s project=%s ts=%s elapsed_ms=%s", agent_id, project_candidate, t1.isoformat(), elapsed_ms)
                        except Exception:
                            logging.exception("[project_ws] Failed to send pong")
                        continue

                    # Получаем и проверяем agent_id
                    incoming_agent_id = data.get("agent_id")
                    if incoming_agent_id is None:
                        incoming_agent_id = str(agent_id)
                    else:
                        incoming_agent_id = str(incoming_agent_id)   
                    if incoming_agent_id and incoming_agent_id != str(agent_id):
                        logging.warning("[project_ws] WS message rejected: incoming_agent_id = %s != agent_id = %s", incoming_agent_id, agent_id)
                        continue

                    # Получаем и проверяем project_id
                    incoming_project_id = data.get("project_id")
                    if incoming_project_id is None:
                        incoming_project_id = str(project_candidate)
                    else:
                        incoming_project_id = str(incoming_project_id)
                    if project_candidate and incoming_project_id and incoming_project_id != str(project_candidate):
                        logging.error("[project_ws] WS message rejected: incoming_project_id = %s != project_candidate = %s", incoming_project_id, project_candidate)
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
                            logging.exception("[project_ws] Failed to update subscription")
                            try:
                                await websocket.send_json({
                                    "type": "subscribe_error",
                                    "req_id": req_id,
                                    "ok": False,
                                    "error": str(ex)
                                })
                            except Exception:
                                logging.warning("[project_ws] Failed to send subscribe_error")
                        continue
                except WebSocketDisconnect as e:
                    logging.info("[project_ws] WS disconnect: %s", e)
                    break
                except RuntimeError as e:
                    logging.error("[project_ws] WebSocket runtime error (probably not accepted or closed): %s", e)
                    break
                except Exception as e:
                    logging.exception("[project_ws] Ошибка чтения JSON в /ws/agent: %s", e)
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
                    logging.exception("[project_ws] normalize_attachments failed, falling back to raw attachments")
                    attachments = attachments if isinstance(attachments, list) else []

                try:
                    if not test_flag:
                        logging.info(
                            "[project_ws] saving user message: business_id = %s agent_id = %s project_id = %s thread_id = %s msg_preview = %s",
                            business_id, incoming_agent_id, incoming_project_id, thread_id, (user_msg or "")[:200]
                        )

                        # Сохраняем сообщение пользователя в БД
                        await insert_bot_user_messages(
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
                            logging.exception("[project_ws] Failed to bump project.updated_at for project=%s", incoming_project_id)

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
                    logging.exception("[project_ws] Ошибка сохранения сообщения в историю")
                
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
                        logging.error("[project_ws] No bot_handler available for agent %s", incoming_agent_id)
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
                    logging.error(f"[project_ws] Ошибка обработки сообщения: {e}", exc_info=True)
                    try:
                        await websocket.send_json({"error": "Внутренняя ошибка сервера"})
                    except Exception:
                        pass
        except Exception as e:
            logging.error(f"[project_ws] Unexpected error in websocket_chat: {e}", exc_info=True)
        finally:
            try:
                client_host, client_port = websocket.scope.get("client", (None, None))
                logging.info(
                    "[project_ws] WS closed (finally): agent_id=%s project=%s thread=%s client=%s:%s state=%s",
                    agent_id, project_candidate, thread_id, client_host, client_port, websocket.application_state
                )
                WSCONN_AGENT.disconnect_agent(websocket, agent_id)
            except Exception:
                logging.exception("[project_ws] Ошибка при отключении менеджера")
            try:
                s = getattr(websocket, 'scope', None)
                logging.debug("[project_ws] websocket.scope on finally: %s", s)
            except Exception:
                pass