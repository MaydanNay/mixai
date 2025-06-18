from typing import Dict
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, customer_id: str):
        """Принимает соединение и регистрирует websocket по customer_id."""
        await websocket.accept()
        self.active_connections[customer_id] = websocket

    def disconnect(self, customer_id: str):
        """Удаляет websocket при отключении."""
        self.active_connections.pop(customer_id, None)

    async def send_personal_message(self, access_token, customer_id, assistant_text, assistant_image):
        """Отправляет сообщение пользователю по customer_id."""
        websocket = self.active_connections.get(customer_id)
        if websocket:
            await websocket.send_json({
                "text_response": assistant_text,
                "image_response": assistant_image
            })



# from asyncio import Lock
# from typing import Dict, List
# from fastapi import WebSocket

# class ConnectionManager:
#     def __init__(self):
#         self.active_connections = {}
#         self.lock = Lock()

#     async def connect(self, websocket: WebSocket, agent_id: str):
#         await websocket.accept()
#         if agent_id not in self.active_connections:
#             self.active_connections[agent_id] = []
#         self.active_connections[agent_id].append(websocket)
#         print(f"Агент {agent_id} подключился к WebSocket")

#     async def disconnect(self, websocket: WebSocket, agent_id: str):
#         async with self.lock:
#             if agent_id in self.active_connections:
#                 self.active_connections[agent_id].remove(websocket)
#                 if not self.active_connections[agent_id]:
#                     del self.active_connections[agent_id]

#     async def send_personal_message(self, message: str, agent_id: str):
#         if agent_id in self.active_connections:
#             for connection in self.active_connections[agent_id]:
#                 await connection.send_text(message)