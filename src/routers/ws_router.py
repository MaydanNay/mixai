from fastapi import APIRouter

from src.modules.clients.chat.controllers.ws_socket import ws_socket
from src.modules.clients.project.controllers.project_ws import project_ws

# Создаем экземпляр APIRouter
ws_router = APIRouter()

# Подключаем маршруты
ws_socket(ws_router)
project_ws(ws_router)