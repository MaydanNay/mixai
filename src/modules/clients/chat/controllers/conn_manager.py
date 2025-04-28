from typing import Dict
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, customer_id: str):
        """Принимает соединение и регистрирует websocket по customer_id.
        """
        await websocket.accept()
        self.active_connections[customer_id] = websocket

    def disconnect(self, customer_id: str):
        """Удаляет websocket при отключении.
        """
        self.active_connections.pop(customer_id, None)

    async def send_personal_message(self, access_token, customer_id, assistant_text, assistant_image):
        """Отправляет сообщение пользователю по customer_id.
        """
        websocket = self.active_connections.get(customer_id)
        if websocket:
            await websocket.send_json({
                "text_response": assistant_text,
                "image_response": assistant_image
            })