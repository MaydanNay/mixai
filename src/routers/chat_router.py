from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.clients.chat.controllers.chat import chat

# Создаем экземпляр APIRouter
mixs_router = APIRouter()
templates_chat = Jinja2Templates(directory="src/modules/clients/chat/public/html")

# Подключаем маршруты private
chat(mixs_router, templates_chat)