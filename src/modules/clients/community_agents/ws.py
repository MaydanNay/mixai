# src/modules/clients/community_agents/ws.py

import asyncio
import logging
import secrets
from uuid import UUID
from typing import Dict, List
from datetime import datetime, timezone
from fastapi import WebSocket, WebSocketDisconnect

MAX_BUF_PER_KEY = 500

class WSConnectionDispatch:
    def __init__(self):
        self.active_connections: Dict[str, List[dict]] = {}
        self.message_buffers: Dict[str, List[dict]] = {}
        self._lock = asyncio.Lock()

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

        async with self._lock:
            self.active_connections.setdefault(key, []).append(entry)
            self.message_buffers.setdefault(key, [])

        # Доставляем буфер по thread / project
        await self._deliver_buffer_for_connection(key, entry)

        logging.info(f"WSCONN_AGENT: зарегистрировано соединение для {key}")


    async def disconnect_agent(self, 
        websocket: WebSocket | None,
        agent_id: str | UUID,
    ):
        key = str(agent_id) 
        async with self._lock:
            conns = self.active_connections.get(key) or []
        
            if websocket is None:
                self.active_connections.pop(key, None)
                return
            
            # Удаляем только те записи, что соответствуют websocket
            new_conns = [c for c in conns if c.get("websocket") is not websocket]
            if new_conns:
                self.active_connections[key] = new_conns
            else:
                self.active_connections.pop(key, None)


    async def append_to_buffer(self, 
        agent_id: str | UUID, 
        role: str, 
        message: dict, 
        created_at = None,
        thread_id: str | UUID = None, 
        project_id: str | UUID = None
    ):
        key = str(agent_id)
        entry = {
            "uid": f"{datetime.now(timezone.utc).isoformat()}_{secrets.token_hex(6)}",
            "role": role,
            "message": message,
            "created_at": created_at or datetime.now(timezone.utc).isoformat(),
            "thread_id": str(thread_id) if thread_id is not None else None,
            "project_id": str(project_id) if project_id is not None else None,
        }

        async with self._lock:
            self.message_buffers.setdefault(key, []).append(entry)
            if len(self.message_buffers[key]) > MAX_BUF_PER_KEY:
                self.message_buffers[key] = self.message_buffers[key][-MAX_BUF_PER_KEY:]


    async def get_buffer(self, 
        agent_id: str | UUID, 
        thread_id: str | UUID = None, 
        project_id: str | UUID = None
    ):
        out = []
        tid = str(thread_id) if thread_id is not None else None
        pid = str(project_id) if project_id is not None else None
        async with self._lock:
            buf = list(self.message_buffers.get(str(agent_id), []))

        for e in buf:
            if tid and e.get("thread_id") and e.get("thread_id") != tid:
                continue
            if pid and e.get("project_id") and e.get("project_id") != pid:
                continue
            raw_msg = e.get("message", {}) or {}
            inner = raw_msg.get("message") if isinstance(raw_msg, dict) and "message" in raw_msg else raw_msg
            text_resp = inner.get("text_response") or inner.get("content") or ""
            attachments = inner.get("attachments", []) if isinstance(inner, dict) else []
            out.append({
                "role": e.get("role"),
                "text_response": text_resp,
                "attachments": attachments,
                "created_at": e.get("created_at"),
                "thread_id": e.get("thread_id"),
                "project_id": e.get("project_id"),
                "task_id": raw_msg.get("task_id") or (inner.get("task_id") if isinstance(inner, dict) else None),
            })
        return out


    async def clear_buffer(self, 
        agent_id: str, 
        thread_id: str | UUID = None, 
        project_id: str | UUID = None
    ):
        key = str(agent_id)
        tid = str(thread_id) if thread_id is not None else None
        pid = str(project_id) if project_id is not None else None
        async with self._lock:
            if key not in self.message_buffers:
                return
            if not tid and not pid:
                self.message_buffers.pop(key, None)
                return

            new_buf = []
            for e in self.message_buffers.get(key, []):
                if tid and e.get("thread_id") == tid:
                    continue
                if pid and e.get("project_id") == pid:
                    continue
                new_buf.append(e)
            self.message_buffers[key] = new_buf


    async def _deliver_buffer_for_connection(self, key: str, conn_entry: dict):
        """Отправляет buffered сообщения
        подходящие под thread / project соединения
        """
        delivered_uids = set()
        async with self._lock:
            buf = list(self.message_buffers.get(key, []))
        if not buf:
            return
        
        websocket = conn_entry.get("websocket")
        thread_id = conn_entry.get("thread_id")
        project_id = conn_entry.get("project_id")

        for e in buf:
            if thread_id and e.get("thread_id") and e["thread_id"] != str(thread_id):
                continue
            if project_id and e.get("project_id") and e["project_id"] != str(project_id):
                continue

            try:
                msg = e.get("message") or {}
                payload = {
                    "type": "ai_response" if e.get("role") != "user" else "sent_message",
                    "message": msg.get("message") if "message" in msg else msg,
                    "created_at": e.get("created_at"),
                    "thread_id": e.get("thread_id"),
                    "project_id": e.get("project_id")
                }

                try:
                    if isinstance(msg, dict) and msg.get("task_id"):
                        payload["task_id"] = msg.get("task_id")
                    else:
                        nested = msg.get("message") if isinstance(msg, dict) else {}
                        if isinstance(nested, dict) and nested.get("task_id"):
                            payload["task_id"] = nested.get("task_id")
                except Exception:
                    logging.exception("Failed to copy task_id from buffer msg to payload")

                top_idemp = msg.get("idempotency_key") or msg.get("message", {}).get("idempotency_key")
                if top_idemp:
                    payload["idempotency_key"] = top_idemp
                    payload["message"] = payload["message"] or {}
                    payload["message"]["idempotency_key"] = top_idemp

                await websocket.send_json(payload)
                delivered_uids.add(e.get("uid"))
            except Exception:
                logging.exception("Ошибка при доставке buffered message для %s", key)

        if delivered_uids:
            async with self._lock:
                self.message_buffers[key] = [e for e in self.message_buffers.get(key, []) if e.get("uid") not in delivered_uids]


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
        updated_entries = []
        async with self._lock:
            conns = self.active_connections.get(key) or []
            for entry in conns:
                if entry.get("websocket") is websocket:
                    if project_id is not None:
                        entry["project_id"] = str(project_id) if project_id is not None else None
                    if thread_id is not None:
                        entry["thread_id"] = str(thread_id) if thread_id is not None else None
                    entry["updated_at"] = datetime.now(timezone.utc).isoformat()
                    updated_entries.append(entry)

        if not updated_entries:
            logging.info("update_subscription: connection entry for agent %s not found (will ignore)", key)
            return
        
        for entry in updated_entries:
            try:
                await self._deliver_buffer_for_connection(key, entry)
            except Exception:
                logging.exception("update_subscription: failed to deliver buffer for %s", key)


    async def send_agent_message(self, agent_id: str, payload: dict):
        """Отправить сообщение в UI агента. Ключ поиска — agent_id.
        payload должен содержать project_id/thread_id/message и т.д.
        """
        key = str(agent_id)
        async with self._lock:
            conns = self.active_connections.get(key) or []
        if not conns:
            logging.warning("send_agent_message: websocket for agent %s not found", agent_id)
            
            # Буферизуем сообщение
            await self.append_to_buffer(
                agent_id = agent_id, 
                role = payload.get("role") or "assistant", 
                message = payload, 
                created_at = payload.get("created_at"), 
                thread_id = payload.get("thread_id"), 
                project_id = payload.get("project_id")
            )
            return

        for entry in conns:
            websocket = entry.get("websocket")
            if payload.get("thread_id") is not None and entry.get("thread_id") != str(payload.get("thread_id")):
                continue
            if payload.get("project_id") is not None and entry.get("project_id") != str(payload.get("project_id")):
                continue
            
            try:
                await websocket.send_json(payload)
            except WebSocketDisconnect:
                logging.info("WebSocketDisconnect when sending to agent %s — removing connection", key)
                async with self._lock:
                    self.active_connections[key] = [c for c in self.active_connections.get(key, []) if c.get("websocket") is not websocket]
                
                # буферизуем payload
                await self.append_to_buffer(
                    agent_id = agent_id, 
                    role = payload.get("role") or "assistant", 
                    message = payload, 
                    created_at = payload.get("created_at"), 
                    thread_id = payload.get("thread_id"), 
                    project_id = payload.get("project_id")
                )
            except Exception:
                logging.exception("Ошибка при отправке сообщения агенту %s — буферизуем", key)
                
                # Буферизуем сообщение
                await self.append_to_buffer(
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
        async with self._lock:
            conns = self.active_connections.get(key) or []
        if not conns:
            logging.warning(f"Нет активных соединений для agent_id: {key}")
            
            # Буферизуем сообщение
            await self.append_to_buffer(
                agent_id = agent_id, 
                role = message.get("role") or "assistant", 
                message = message, 
                created_at = message.get("created_at"), 
                thread_id = thread_id, 
                project_id = project_id
            )
            return

        for entry in conns:
            ws = entry.get("websocket")
            if thread_id is not None and entry.get("thread_id") != str(thread_id):
                continue
            if project_id is not None and entry.get("project_id") != str(project_id):
                continue

            try:
                await ws.send_json(message)
            except WebSocketDisconnect:
                logging.info("WebSocketDisconnect when sending to agent %s — removing connection", key)
                async with self._lock:
                    self.active_connections[key] = [c for c in self.active_connections.get(key, []) if c.get("websocket") is not ws]
                
                # Буферизуем сообщение
                await self.append_to_buffer(
                    agent_id = agent_id, 
                    role = message.get("role") or "assistant", 
                    message = message, 
                    created_at = message.get("created_at"), 
                    thread_id = thread_id, 
                    project_id = project_id
                )
            except Exception:
                logging.exception("Ошибка при отправке сообщения агенту %s — буферизуем", key)
                
                # Буферизуем сообщение
                await self.append_to_buffer(
                    agent_id = agent_id, 
                    role = message.get("role") or "assistant", 
                    message = message, 
                    created_at = message.get("created_at"), 
                    thread_id = thread_id, 
                    project_id = project_id
                )

WSCONN_DISPATCH = WSConnectionDispatch()