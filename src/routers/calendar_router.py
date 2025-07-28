from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.calendar.controllers.calendar import calendar

calendar_router = APIRouter()

# Базовая папка для ваших HTML-шаблонов
templates_chat = Jinja2Templates(directory="src/modules/clients/chat/public/html")

# Перекрываем loader, чтобы он искал сразу в двух папках
templates_chat.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/calendar/public/html"),
    FileSystemLoader("src/modules/mixlink"),
])

# Регистрируем роуты
calendar(calendar_router, templates_chat)