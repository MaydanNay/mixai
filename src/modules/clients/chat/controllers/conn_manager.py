from typing import Dict
from fastapi import APIRouter, Request, WebSocket

class ConnectionManager:
    def __init__(self):
        # храним websocket по user_id
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, user_id: str):
        # принимаем соединение и регистрируем
        await websocket.accept()
        self.active_connections[user_id] = websocket

    def disconnect(self, user_id: str):
        # удаляем при отключении
        self.active_connections.pop(user_id, None)

    async def send_personal_message(self, access_token, customer_id, assistant_text, assistant_image):
        # если подключение всё ещё активно, шлём
        websocket = self.active_connections.get(customer_id)
        if websocket:
            # await websocket.send_json(message)
            await websocket.send_json({
                "text_response": assistant_text,
                "image_response": assistant_image
            })