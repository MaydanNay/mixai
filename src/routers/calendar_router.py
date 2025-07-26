from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from src.modules.clients.calendar.controllers.calendar_user import calendar_user
from src.modules.clients.calendar.controllers.calendar_manager import calendar_manager
from src.modules.clients.calendar.controllers.calendar_business import calendar_business

calendar_router = APIRouter()

# Базовая папка для ваших HTML-шаблонов
templates_chat = Jinja2Templates(directory="src/modules/clients/chat/public/html")

# Перекрываем loader, чтобы он искал сразу в двух папках
templates_chat.env.loader = ChoiceLoader([
    FileSystemLoader("src/modules/clients/calendar/public/html"),
    FileSystemLoader("src/modules/mixlink"),
])

# Регистрируем роуты
calendar_user(calendar_router, templates_chat)
calendar_manager(calendar_router, templates_chat)
calendar_business(calendar_router, templates_chat)