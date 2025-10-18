import logging
from typing import Dict, List

from fastapi import WebSocket, WebSocketDisconnect


class WSConnectionDispatch:
    """Лёгкий менеджер для подписки на события dispatch (broadcast).
    Ключ — произвольный dispatch_id (например task_id или business_id).
    """
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}


    async def connect(self, websocket: WebSocket, dispatch_id: str):
        key = str(dispatch_id)
        logging.info(f"WSCONN_DISPATCH: подключение для dispatch_id: {key}")
        try:
            await websocket.accept()
        except RuntimeError:
            pass
        if key not in self.active_connections:
            self.active_connections[key] = []
        self.active_connections[key].append(websocket)
        logging.info(f"WSCONN_DISPATCH: соединений для {key} = {len(self.active_connections[key])}")


    def disconnect(self, websocket: WebSocket, dispatch_id: str):
        key = str(dispatch_id)
        if key in self.active_connections:
            try:
                self.active_connections[key].remove(websocket)
            except ValueError:
                logging.warning("disconnect: websocket not found in list for %s", key)
            if not self.active_connections[key]:
                del self.active_connections[key]
        logging.info(f"WSCONN_DISPATCH: отключено соединение для {key}")


    async def send_message(self, dispatch_id: str, message: dict):
        """Отправляет сообщение всем подписчикам dispatch_id"""
        key = str(dispatch_id)
        if key not in self.active_connections:
            logging.debug(f"WSCONN_DISPATCH: нет подписчиков для {key}")
            return
        conns = list(self.active_connections.get(key, []))
        for ws in conns:
            try:
                await ws.send_json(message)
            except WebSocketDisconnect:
                logging.info("WSCONN_DISPATCH: WebSocketDisconnect при отправке для %s", key)
                self.disconnect(ws, key)
            except Exception:
                logging.exception("WSCONN_DISPATCH: Ошибка отправки для %s", key)
                self.disconnect(ws, key)


WSCONN_DISPATCH = WSConnectionDispatch()

import logging
from typing import Any
from fastapi import WebSocket

from src.modules.clients.chat.controllers.conn_manager import WSCONN_AGENT

class WSConnectionUnified:
    """Адаптер: единый manager, который предоставляет оба метода:
       - send_message(dispatch_id, message)   -> broadcast (WSCONN_DISPATCH)
       - send_agent_message(agent_id, payload)-> per-agent (WSCONN_AGENT)
       Также можно расширить/логировать здесь.
    """
    def __init__(self, agent_manager=None, dispatch_manager=None):
        self.agent_manager = agent_manager
        self.dispatch_manager = dispatch_manager

    # broadcast
    async def send_message(self, dispatch_id: str, message: dict):
        if not self.dispatch_manager:
            logging.warning("WSConnectionUnified: dispatch_manager not configured")
            return
        await self.dispatch_manager.send_message(dispatch_id, message)

    # per-agent (existing API expected by dispatch_community)
    async def send_agent_message(self, agent_id: str, payload: dict):
        if not self.agent_manager:
            logging.warning("WSConnectionUnified: agent_manager not configured")
            return
        # WSCONN_AGENT has send_agent_message/send_personal_message etc.
        # prefer send_agent_message if exists, fallback to send_personal_message
        if hasattr(self.agent_manager, "send_agent_message"):
            await self.agent_manager.send_agent_message(agent_id=agent_id, payload=payload)
        elif hasattr(self.agent_manager, "send_personal_message"):
            # adapt signature: send_personal_message(message, agent_id, ...)
            await self.agent_manager.send_personal_message(message=payload, agent_id=agent_id)
        else:
            logging.warning("agent_manager has no send_agent_message/send_personal_message")

# Создаём глобальный экземпляр, который можно импортировать
WSCONN_UNIFIED = WSConnectionUnified(agent_manager=WSCONN_AGENT, dispatch_manager=WSCONN_DISPATCH)
