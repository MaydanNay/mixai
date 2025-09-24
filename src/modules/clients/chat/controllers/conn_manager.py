import secrets
import logging
from uuid import UUID
from typing import Dict, List
from fastapi import Request, WebSocket, WebSocketDisconnect
from datetime import datetime, timezone

MAX_BUF_PER_KEY = 500

class WSConnectionAgent:
    def __init__(self):
        self.active_connections: Dict[str, List[dict]] = {}
        self.message_buffers: Dict[str, List[dict]] = {}

    async def connect_agent(self, 
        websocket: WebSocket, 
        agent_id: str | UUID, 
        thread_id: str | UUID = None, 
        project_id: str | UUID = None
    ):
        key = str(agent_id)
        entry = {
            "websocket": websocket,
            "thread_id": str(thread_id) if thread_id is not None else None,
            "project_id": str(project_id) if project_id is not None else None,
            "connected_at": datetime.now(timezone.utc).isoformat()
        }
        try:
            await websocket.accept()
        except RuntimeError:
            pass
        except Exception as e:
            logging.exception("Failed to accept websocket for agent %s: %s", key, e)

        self.active_connections.setdefault(key, []).append(entry)
        self.message_buffers.setdefault(key, [])

        # Доставляем буфер по thread / project
        await self._deliver_buffer_for_connection(key, entry)

        logging.info(f"WSCONN_AGENT: зарегистрировано соединение для {key}")

    def disconnect_agent(self, 
        websocket: WebSocket,
        agent_id: str | UUID,
    ):
        key = str(agent_id) 
        conns = self.active_connections.get(key)
        if not conns:
            return
        
        if websocket is None:
            self.active_connections.pop(key, None)
            return
        
        # Удаляем только те записи, что соответствуют websocket
        self.active_connections[key] = [c for c in conns if c.get("websocket") is not websocket]
        if not self.active_connections[key]:
            self.active_connections.pop(key, None)


    def append_to_buffer(self, 
        agent_id: str | UUID, 
        role: str, 
        message: dict, 
        created_at = None,
        thread_id: str | UUID = None, 
        project_id: str | UUID = None
    ):
        key = str(agent_id)
        self.message_buffers.setdefault(key, [])
        entry = {
            "uid": f"{datetime.now(timezone.utc).isoformat()}_{secrets.token_hex(6)}",
            "role": role,
            "message": message,
            "created_at": created_at or datetime.now(timezone.utc).isoformat(),
            "thread_id": str(thread_id) if thread_id is not None else None,
            "project_id": str(project_id) if project_id is not None else None,
            
        }
        self.message_buffers[key].append(entry)
        if len(self.message_buffers[key]) > MAX_BUF_PER_KEY:
            self.message_buffers[key] = self.message_buffers[key][-MAX_BUF_PER_KEY:]


    def get_buffer(self, 
        agent_id: str | UUID, 
        thread_id: str | UUID = None, 
        project_id: str | UUID = None
    ):
        out = []
        for e in self.message_buffers.get(str(agent_id), []):
            if thread_id and e.get("thread_id") and e.get("thread_id") != thread_id:
                continue
            if project_id and e.get("project_id") and e.get("project_id") != project_id:
                continue
            msg = e.get("message", {})
            out.append({
                "role": e.get("role"),
                "text_response": msg.get("text_response") or msg.get("content") or "",
                "attachments": msg.get("attachments", []),
                "created_at": e.get("created_at"),
                "thread_id": e.get("thread_id"),
                "project_id": e.get("project_id"),
            })
        return out


    def clear_buffer(self, 
        agent_id: str, 
        thread_id: str | UUID = None, 
        project_id: str | UUID = None
    ):
        key = str(agent_id)
        if key not in self.message_buffers:
            return
        if not thread_id and not project_id:
            self.message_buffers.pop(key, None)
            return
        
        # Оставляем в буфере только те, что не соответствуют фильтру
        new_buf = []
        for e in self.message_buffers.get(key, []):
            if thread_id and e.get("thread_id") == thread_id:
                continue
            if project_id and e.get("project_id") == project_id:
                continue
            new_buf.append(e)
        self.message_buffers[key] = new_buf


    async def _deliver_buffer_for_connection(self, key: str, conn_entry: dict):
        """Отправляет buffered сообщения
        подходящие под thread / project соединения
        """
        delivered_uids = set()
        buf = list(self.message_buffers.get(key, []))
        if not buf:
            return
        
        websocket = conn_entry.get("websocket")
        thread_id = conn_entry.get("thread_id")
        project_id = conn_entry.get("project_id")

        to_remove = []
        # for i, e in enumerate(buf):
        for e in buf:
            if thread_id and e.get("thread_id") and e["thread_id"] != str(thread_id):
                continue
            if project_id and e.get("project_id") and e["project_id"] != str(project_id):
                continue

            # Отправляем
            try:
                msg = e.get("message") or {}
                top_idemp = msg.get("idempotency_key") or msg.get("message", {}).get("idempotency_key")
                payload = {
                    "type": "ai_response" if e.get("role") != "user" else "sent_message",
                    "message": msg.get("message") if "message" in msg else msg,
                    "created_at": e.get("created_at"),
                    "thread_id": e.get("thread_id"),
                    "project_id": e.get("project_id")
                }
                if top_idemp:
                    payload["idempotency_key"] = top_idemp
                    payload["message"] = payload["message"] or {}
                    payload["message"]["idempotency_key"] = top_idemp
                await websocket.send_json(payload)
                delivered_uids.add(e.get("uid"))
                # to_remove.append(i)
            except Exception:
                logging.exception("Ошибка при доставке buffered message для %s", key)

        # Теперь отфильтруем оригинал, оставив только те, что не доставлены
        if delivered_uids:
            self.message_buffers[key] = [e for e in self.message_buffers.get(key, []) if e.get("uid") not in delivered_uids]
     
        # # Удаляем доставленные из буфера
        # if to_remove:
        #     self.message_buffers[key] = [v for idx, v in enumerate(buf) if idx not in to_remove]


    async def update_subscription(self, 
        agent_id: str,
        websocket: WebSocket, 
        project_id: str | UUID = None, 
        thread_id: str | UUID = None
    ):
        """Обновить project_id/thread_id для конкретного соединения (по agent_id + websocket).
        Вызывается когда UI переключился на другой проект.
        """
        key = str(agent_id)
        conns = self.active_connections.get(key) or []
        updated = False
        for entry in conns:
            if entry.get("websocket") is websocket:
                if project_id is not None:
                    entry["project_id"] = str(project_id) if project_id is not None else None
                if thread_id is not None:
                    entry["thread_id"] = str(thread_id) if thread_id is not None else None
                entry["updated_at"] = datetime.now(timezone.utc).isoformat()
                updated = True
                try:
                    await self._deliver_buffer_for_connection(key, entry)
                except Exception:
                    logging.exception("update_subscription: failed to deliver buffer for %s", key)
        if not updated:
            logging.info("update_subscription: connection entry for agent %s not found (will ignore)", key)


    async def send_agent_message(self, agent_id: str, payload: dict):
        """Отправить сообщение в UI агента. Ключ поиска — agent_id.
        payload должен содержать project_id/thread_id/message и т.д.
        """
        key = str(agent_id)
        conns = self.active_connections.get(key) or []
        if not conns:
            logging.warning("send_agent_message: websocket for agent %s not found", agent_id)
            return

        for entry in list(conns):
            websocket = entry.get("websocket")
            try:
                await websocket.send_json(payload)
            except WebSocketDisconnect:
                logging.info("WebSocketDisconnect when sending to agent %s — removing connection", key)
                self.active_connections[key] = [c for c in self.active_connections.get(key, []) if c.get("websocket") is not websocket]
                
                # буферизуем payload
                self.append_to_buffer(
                    agent_id = agent_id, 
                    role = payload.get("role") or "assistant", 
                    message = payload, 
                    created_at = payload.get("created_at"), 
                    thread_id = payload.get("thread_id"), 
                    project_id = payload.get("project_id")
                )
            except Exception:
                logging.exception("Ошибка при отправке сообщения агенту %s — буферизуем", key)
                self.append_to_buffer(
                    agent_id = agent_id, 
                    role = payload.get("role") or "assistant", 
                    message = payload, 
                    created_at = payload.get("created_at"), 
                    thread_id = payload.get("thread_id"), 
                    project_id = payload.get("project_id")
                )


    async def send_personal_message(self, 
        message: dict, 
        agent_id: str | UUID, 
        thread_id: str | UUID = None, 
        project_id: str | UUID = None
    ):
        key = str(agent_id)
        conns = self.active_connections.get(key) or []
        if not conns:
            logging.warning(f"Нет активных соединений для agent_id: {key}")
            
            # Буферизуем чтобы доставить позже
            self.append_to_buffer(
                agent_id = agent_id, 
                role = message.get("role") or "assistant", 
                message = message, 
                created_at = message.get("created_at"), 
                thread_id = thread_id, 
                project_id = project_id
            )
            return

        for entry in list(conns):
            ws = entry.get("websocket")
            if thread_id is not None and entry.get("thread_id") != str(thread_id):
                continue
            if project_id is not None and entry.get("project_id") != str(project_id):
                continue

            try:
                await ws.send_json(message)
            except WebSocketDisconnect:
                logging.info("WebSocketDisconnect when sending to agent %s — removing connection", key)
                self.active_connections[key] = [c for c in self.active_connections.get(key, []) if c.get("websocket") is not ws]
                self.append_to_buffer(
                    agent_id = agent_id, 
                    role = message.get("role") or "assistant", 
                    message = message, 
                    created_at = message.get("created_at"), 
                    thread_id = thread_id, 
                    project_id = project_id
                )
            except Exception:
                logging.exception("Ошибка при отправке сообщения агенту %s — буферизуем", key)
                self.append_to_buffer(
                    agent_id = agent_id, 
                    role = message.get("role") or "assistant", 
                    message = message, 
                    created_at = message.get("created_at"), 
                    thread_id = thread_id, 
                    project_id = project_id
                )

WSCONN_AGENT = WSConnectionAgent()
















class WSConnectionBusiness:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}


    async def connect(self, websocket: WebSocket, business_id: str | UUID):
        business_key = str(business_id)
        logging.info(f"WSCONN_BUSINESS: зарегистрировано соединение для business_id: {business_id}")
        try:
            await websocket.accept()
        except RuntimeError:
            pass
        if business_key not in self.active_connections:
            self.active_connections[business_key] = []
        self.active_connections[business_key].append(websocket)
        logging.info(f"Подключено WebSocket для business_id: {business_key}")


    def disconnect(self, websocket: WebSocket, business_id: str | UUID):
        business_key = str(business_id)
        if business_key in self.active_connections:
            try:
                self.active_connections[business_key].remove(websocket)
            except ValueError:
                logging.warning("disconnect: websocket not found in list for %s", business_key)
            if not self.active_connections[business_key]:
                del self.active_connections[business_key]
        logging.info(f"Отключено WebSocket для business_id: {business_key}")


    async def send_personal_message(self, message: dict, business_id: str | UUID):
        business_key = str(business_id)
        if business_key in self.active_connections:
            conns = list(self.active_connections[business_key])
            for connection in conns:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logging.exception(f"Ошибка отправки WS на connection для {business_key}: {e}")
        else:
            logging.warning(f"Нет активных соединений для business_id: {business_key}")

WSCONN_BUSINESS = WSConnectionBusiness()






class WSConnectionUser:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}


    async def connect(self, websocket: WebSocket, user_id: str | UUID):
        user_key = str(user_id)
        logging.info(f"WSCONN_USER: зарегистрировано соединение для user_id: {user_key}")
        try:
            await websocket.accept()
        except RuntimeError:
            pass
        if user_key not in self.active_connections:
            self.active_connections[user_key] = []
        self.active_connections[user_key].append(websocket)
        logging.info(f"Подключено WebSocket для user_id: {user_key}")


    def disconnect(self, websocket: WebSocket, user_id: str | UUID):
        user_key = str(user_id)
        if user_key in self.active_connections:
            try:
                self.active_connections[user_key].remove(websocket)
            except ValueError:
                logging.warning("disconnect: websocket not found in list for %s", user_key)
            if not self.active_connections[user_key]:
                del self.active_connections[user_key]
        logging.info(f"Отключено WebSocket для user_id: {user_key}")


    async def send_personal_message(self, message: dict, user_id: str | UUID):
        user_key = str(user_id)
        if user_key in self.active_connections:
            conns = list(self.active_connections[user_key])
            for connection in conns:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logging.exception(f"Ошибка отправки WS на connection для {user_key}: {e}")
        else:
            logging.warning(f"Нет активных соединений для user_id: {user_key}")

WSCONN_USER = WSConnectionUser()