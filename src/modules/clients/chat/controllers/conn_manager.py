import logging
from typing import Dict, List
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, agent_id: str):
        await websocket.accept()
        if agent_id not in self.active_connections:
            self.active_connections[agent_id] = []
        self.active_connections[agent_id].append(websocket)
        logging.info(f"Подключено WebSocket для agent_id: {agent_id}")

    def disconnect(self, websocket: WebSocket, agent_id: str):
        if agent_id in self.active_connections:
            self.active_connections[agent_id].remove(websocket)
            if not self.active_connections[agent_id]:
                del self.active_connections[agent_id]
        logging.info(f"Отключено WebSocket для agent_id: {agent_id}")

    async def send_personal_message(self, message: dict, agent_id: str):
        if agent_id in self.active_connections:
            for connection in self.active_connections[agent_id]:
                await connection.send_json(message)
        else:
            logging.warning(f"Нет активных соединений для agent_id: {agent_id}")

manager_chat = ConnectionManager()