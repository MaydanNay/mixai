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



class WSConnectionAgent:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.message_buffers: Dict[str, list] = {}


    async def connect_agent(self, websocket: WebSocket, customer_id: str):
        customer_key = str(customer_id)
        logging.info(f"WSCONN_AGENT: зарегистрировано соединение для {customer_key}")
        try:
            await websocket.accept()
        except RuntimeError:
            pass
        self.active_connections[customer_key] = websocket
        if customer_key not in self.message_buffers:
            self.message_buffers[customer_key] = []


    def disconnect_agent(self, customer_id: str):
        customer_key = str(customer_id) 
        self.active_connections.pop(customer_key, None)


    def append_to_buffer(self, customer_id: str, role: str, message: dict, created_at=None):
        key = str(customer_id)
        if key not in self.message_buffers:
            self.message_buffers[key] = []
        entry = {
            "role": role,
            "message": message,
            "created_at": created_at or datetime.now(timezone.utc).isoformat()
        }
        self.message_buffers[key].append(entry)


    def get_buffer(self, customer_id: str):
        out = []
        for e in self.message_buffers.get(str(customer_id), []):
            msg = e.get("message", {})
            out.append({
                "role": e.get("role"),
                "text_response": msg.get("text_response") or msg.get("content") or "",
                "attachments": msg.get("attachments", []),
                "created_at": e.get("created_at")
            })
        return out


    def clear_buffer(self, customer_id: str):
        self.message_buffers.pop(str(customer_id), None)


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