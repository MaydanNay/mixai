from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.chat.controllers.chat import chat
from src.modules.clients.chat.controllers.chat_agent import chat_agent

# Создаем экземпляр APIRouter
mixs_router = APIRouter()
templates_chat = Jinja2Templates(directory="src/modules/clients/chat/public/html")

# Добавляем еще несколько директорий
templates_chat.env.loader = ChoiceLoader([FileSystemLoader("src/modules/mixlink")])

# Подключаем маршруты private
chat(mixs_router, templates_chat)
chat_agent(mixs_router, templates_chat)
