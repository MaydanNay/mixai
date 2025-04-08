from fastapi import APIRouter
from fastapi.templating import Jinja2Templates

from src.modules.mixs.chat.controllers.chat import chat
from src.modules.mixs.calendar.controllers.calendar import tool_calendar

# Создаем экземпляр APIRouter
mixs_router = APIRouter()
templates_chat = Jinja2Templates(directory="src/modules/mixs/chat/public/html")
templates_calendar = Jinja2Templates(directory="src/modules/mixs/calendar/public/html")

# Подключаем маршруты private
chat(mixs_router, templates_chat)
tool_calendar(mixs_router, templates_calendar)
