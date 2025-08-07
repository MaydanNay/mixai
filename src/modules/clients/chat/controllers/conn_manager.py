import logging
from typing import Dict, List
from fastapi import Request, WebSocket

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, agent_id: str):
        logging.info(f"manager_chat.connect: зарегистрировано соединение для agent={agent_id}")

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



class ConnectionAgent:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect_agent(self, request: Request, websocket: WebSocket, customer_id: str):
        """Принимает соединение и регистрирует websocket по customer_id.
        """
        await websocket.accept()
        self.active_connections[customer_id] = websocket

    def disconnect_agent(self, customer_id: str):
        """Удаляет websocket при отключении.
        """
        self.active_connections.pop(customer_id, None)

    async def send_agent_message(self, access_token, customer_id, assistant_text, assistant_image):
        """Отправляет сообщение пользователю по customer_id.
        """
        websocket = self.active_connections.get(customer_id)
        if websocket:
            await websocket.send_json({
                "text_response": assistant_text,
                "image_response": assistant_image
            })