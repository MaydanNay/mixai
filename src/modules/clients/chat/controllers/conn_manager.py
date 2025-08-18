import logging
from uuid import UUID
from typing import Dict, List
from fastapi import Request, WebSocket
from datetime import datetime, timezone

class WSConnectionBusiness:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}


    async def connect(self, websocket: WebSocket, business_id: str | UUID):
        business_key = str(business_id)
        logging.info(f"WSCONN_BUSINESS.connect: зарегистрировано соединение для business = {business_id}")

        await websocket.accept()
        if business_key not in self.active_connections:
            self.active_connections[business_key] = []
        self.active_connections[business_key].append(websocket)
        logging.info(f"Подключено WebSocket для business_id: {business_key}")


    def disconnect(self, websocket: WebSocket, business_id: str | UUID):
        business_key = str(business_id)
        if business_key in self.active_connections:
            self.active_connections[business_key].remove(websocket)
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



class WSConnectionAgent:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}


    async def connect_agent(self, websocket: WebSocket, customer_id: str):
        customer_key = str(customer_id)
        logging.info(f"WSCONN_BUSINESS.connect: зарегистрировано соединение для agent={customer_key}")

        await websocket.accept()
        self.active_connections[customer_key] = websocket


    def disconnect_agent(self, customer_id: str):
        customer_key = str(customer_id) 
        self.active_connections.pop(customer_key, None)


    async def send_agent_message(self, access_token, customer_id, assistant_text, assistant_image):
        customer_key = str(customer_id)
        websocket = self.active_connections.get(customer_key)
        if not websocket:
            logging.warning("send_agent_message: websocket for %s not found", customer_id)
            return
    
        try:
            await websocket.send_json({
                "type": "ai_response",
                "message": {
                    "text_response": assistant_text or "",
                    "attachments": assistant_image or []
                },
                "created_at": datetime.now(timezone.utc).isoformat()
            })
        except Exception:
            logging.exception("Ошибка при отправке сообщения агенту %s", customer_id)

WSCONN_AGENT = WSConnectionAgent()