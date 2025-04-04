from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.mix_chat.chat import chat

# Создаем экземпляр APIRouter
chat_router = APIRouter()
templates = Jinja2Templates(directory="src/modules/mix_chat")

# Подключаем маршруты private
chat(chat_router, templates)