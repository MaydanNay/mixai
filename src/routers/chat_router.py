from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.chat.controllers.chat import chat
from src.modules.clients.chat.controllers.chat_user import chat_user
from src.modules.clients.chat.controllers.chat_agent import chat_agent
from src.modules.clients.chat.controllers.media_upload import media_upload

mixs_router = APIRouter()

# Базовая папка для ваших HTML-шаблонов
templates_chat = Jinja2Templates(directory="src/modules/clients/chat/public/html")

# Перекрываем loader, чтобы он искал сразу в двух папках
templates_chat.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/chat/public/html"),
    FileSystemLoader("src/modules/mixlink"),
])

# Регистрируем роуты
chat(mixs_router, templates_chat)
chat_user(mixs_router, templates_chat)
chat_agent(mixs_router, templates_chat)
media_upload(mixs_router, templates_chat)
