from fastapi import APIRouter

from src.modules.clients.chat.controllers.ws_socket import ws_socket

# Создаем экземпляр APIRouter
ws_router = APIRouter()

# Подключаем маршруты
ws_socket(ws_router)